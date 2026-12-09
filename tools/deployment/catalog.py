"""Read immutable main objects without switching a branch or reading a dirty manifest."""

import io
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from tools import workbench_dashboard as dashboard

from .common import child, digest, load, require, save


def git(repo, *args, data=None, timeout=120):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=data,
        capture_output=True,
        check=False,
        timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never"},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git operation failed.")
    return result.stdout


def blobs(repo, names):
    names = list(names)
    stream = io.BytesIO(git(repo, "cat-file", "--batch", data=("\n".join(names) + "\n").encode()))
    for name in names:
        header = stream.readline().split()
        require(len(header) == 3 and header[1] == b"blob", "Missing canonical manifest.")
        yield name, json.loads(stream.read(int(header[2])))
        stream.read(1)


def releases(manifest):
    slots = manifest.get("state", {}).get("releases", {})
    for key in ("rollback", "accepted", "current"):
        r = slots.get(key)
        if isinstance(r, dict) and isinstance(r.get("artifact"), dict) and r["artifact"].get("sha256"):
            yield r


# Reviewed common-metadata projects whose implementation only affects client rendering.
CLIENT_FUNCTION = {"bge-ctm"}
# Release notes in matcha-flavoured-data/TESTING.md specify this pair.
PAIRS = [(("matcha-flavoured-data", 4), ("ribbits-26.2", 30))]


class Catalog:
    def __init__(self, repo, local, refresh=True, client_backups=None):
        self.repo, self.local = repo, local
        self.client_backups = client_backups
        self.stale = ""
        if refresh:
            try:
                git(repo, "fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main", timeout=40)
            except (ValueError, OSError, subprocess.TimeoutExpired):
                self.stale = "Refresh unavailable. Showing cached origin/main."
        self.head = git(repo, "rev-parse", "origin/main").decode().strip()
        paths = (
            git(repo, "ls-tree", "-r", "--name-only", self.head, "projects", "resourcepacks").decode().splitlines()
        )
        paths = [p for p in paths if re.fullmatch(r"(projects|resourcepacks)/[\w.-]+/WORKBENCH_STATUS.json", p)]
        self.projects = {}
        self.paths = {}
        for spec, m in blobs(repo, (self.head + ":" + p for p in paths)):
            uid = m["identity"]["uuid"]
            self.projects[uid] = m
            self.paths[uid] = Path(spec.split(":", 1)[1]).parent
        state = json.loads(git(repo, "show", self.head + ":WORKBENCH_SERVER_STATE.json"))
        require(state["schema_version"] == 2, "Unsupported server state format.")
        self.server = {u: dashboard._release_identity(v, u) for u, v in state["projects"].items()}
        self.history = self._history()
        self.by_hash = {}
        for uid, records in self.history.items():
            for sha in records:
                self.by_hash.setdefault(sha, []).append(uid)

    def _history(self):
        cache = child(self.local, "canonical-history.json")
        previous = load(cache, {})
        if previous.get("format") != 2:
            previous = {}
        if previous.get("head") == self.head:
            return previous["releases"]
        history = {}
        rev = self.head
        if previous.get("head"):
            try:
                git(self.repo, "merge-base", "--is-ancestor", previous["head"], self.head)
                rev = previous["head"] + ".." + self.head
                history = previous["releases"]
            except ValueError:
                pass
        raw = git(
            self.repo,
            "log",
            "--first-parent",
            "--reverse",
            "--raw",
            "--no-abbrev",
            "--format=",
            "--no-renames",
            "--diff-filter=AM",
            rev,
            "--",
            "projects/*/WORKBENCH_STATUS.json",
            "resourcepacks/*/WORKBENCH_STATUS.json",
        ).decode()
        objects = list(dict.fromkeys(line.split()[3] for line in raw.splitlines() if line.startswith(":")))
        for _, m in blobs(self.repo, objects) if objects else ():
            uid = m.get("identity", {}).get("uuid")
            if uid not in self.projects:
                continue
            for r in releases(m):
                remember(history.setdefault(uid, {}), r)
            current = m.get("state", {}).get("releases", {}).get("current")
            if current and current.get("artifact"):
                row = history.get(uid, {}).get(current["artifact"].get("sha256"))
                if row is not None:
                    row["runtime"] = m["state"].get("validation", {}).get("runtime", "")
        for uid, m in self.projects.items():
            for r in releases(m):
                remember(history.setdefault(uid, {}), r)
            if self.server.get(uid, {}).get("artifact"):
                remember(history.setdefault(uid, {}), self.server[uid], fallback=True)
        save(cache, {"format": 2, "head": self.head, "releases": history})
        return history

    def retained(self, uid, r):
        name = r["artifact"]["filename"]
        path = child(self.repo, *self.paths[uid].parts, "artifacts", name)
        if not path.is_file():
            canonical = self.history.get(uid, {}).get(r["artifact"]["sha256"])
            if canonical:
                path = child(self.repo, *self.paths[uid].parts, "artifacts", canonical["artifact"]["filename"])
        if not path.is_file():
            path = child(self.local, "blobs", r["artifact"]["sha256"])
        if not path.is_file() and self.client_backups:
            path = child(self.client_backups, "blobs", r["artifact"]["sha256"])
        require(path.is_file(), "Missing retained artifact: " + name)
        require(digest(path) == r["artifact"]["sha256"], "Corrupt retained artifact: " + name)
        return path

    def records(self, scanner):
        statuses = {u: (self.repo / self.paths[u] / "WORKBENCH_STATUS.json", m) for u, m in self.projects.items()}

        def fingerprint_file(path):
            row = scanner.file(path, pack=path.suffix.lower() == ".zip")
            return row["sha"], path.stat().st_mtime_ns

        return dashboard.build_project_records(statuses, self.server, fingerprint_file=fingerprint_file)

    def publish_server(self, baseline, changes):
        # An isolated checkout contains only public controls needed by repository validation.
        # Push is fast-forward only. A concurrent main push rejects this transaction.
        git(self.repo, "fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main")
        head = git(self.repo, "rev-parse", "origin/main").decode().strip()
        state = json.loads(git(self.repo, "show", head + ":WORKBENCH_SERVER_STATE.json"))
        require(state["projects"] == baseline and head == self.head, "Main changed. Refresh and review again.")
        state["projects"].update(changes)
        state["projects"] = {u: v for u, v in state["projects"].items() if v is not None}
        url = git(self.repo, "remote", "get-url", "origin").decode().strip()
        with tempfile.TemporaryDirectory(dir=self.local) as directory:
            checkout = Path(directory)
            git(checkout, "clone", "--shared", "--no-checkout", str(self.repo), ".")
            patterns = [
                "/*",
                "!/*/",
                "/.github/",
                "/tools/",
                "/schemas/",
                "/projects/*/WORKBENCH_STATUS.json",
                "/projects/*/TESTING.md",
                "/projects/*/CODEX_LOG.md",
                "/resourcepacks/*/WORKBENCH_STATUS.json",
                "/resourcepacks/*/TESTING.md",
                "/resourcepacks/*/CODEX_LOG.md",
            ]
            git(checkout, "sparse-checkout", "set", "--no-cone", "--stdin", data="\n".join(patterns).encode())
            git(checkout, "checkout", "--detach", head)
            dashboard.write_server_state(checkout, state["projects"])
            from tools.workbench import validate_repository

            validate_repository(checkout)
            git(checkout, "add", "--", "WORKBENCH_SERVER_STATE.json")
            git(checkout, "commit", "-m", "Record owner-confirmed Workbench server deployments")
            git(checkout, "push", url, "HEAD:refs/heads/main")
            return git(checkout, "rev-parse", "HEAD").decode().strip()


def remember(records, release, fallback=False):
    sha = release["artifact"]["sha256"]
    if not re.fullmatch("[0-9a-f]{64}", sha):
        return
    old = records.get(sha, {})
    if fallback and old:
        return
    records[sha] = {
        **old,
        **{
            k: release[k]
            for k in ("version", "artifact", "canary", "summary", "source_commit")
            if release.get(k) is not None
        },
    }
