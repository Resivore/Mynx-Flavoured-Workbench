"""Exercise deployment through real Git objects, ZIPs and transactions in a private fixture."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import workbench_dashboard as dashboard
from tools.deployment.catalog import Catalog, git
from tools.deployment.common import Refused, child, digest, import_path, leaf, save, target
from tools.deployment.desktop import document, validate_message
from tools.deployment.engine import Engine
from tools.deployment.planner import check_pairs, satisfies


def archive(mid, version, deps=None, env="*", pack=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        if pack:
            z.writestr("pack.mcmeta", json.dumps({"pack": {"description": version}}))
        else:
            z.writestr(
                "fabric.mod.json",
                json.dumps({"id": mid, "version": version, "depends": deps or {}, "environment": env}),
            )
    return stream.getvalue()


def release(name, version, data, canary):
    return {
        "version": version,
        "canary": canary,
        "artifact": {"filename": name, "sha256": hashlib.sha256(data).hexdigest()},
        "built_at": "2026-01-01T00:00:00Z",
        "source_commit": "a" * 40,
        "summary": "Summary " + name,
    }


class DesktopFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Fixture")
        git(self.repo, "config", "user.email", "test@example.invalid")
        self.local = self.base / "local"
        self.profile = self.base / "ModrinthApp/profiles/Fixture Player"
        self.mods = self.profile / "mods"
        self.packs = self.profile / "resourcepacks"
        self.mods.mkdir(parents=True)
        self.packs.mkdir()
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"APPDATA": str(self.base)}).start()
        self.platform = {"game_version": "26.2", "loader_version": "0.19.3"}
        patch("tools.deployment.engine.launcher", return_value=(self.platform, {})).start()
        patch("tools.deployment.engine.quiet_launcher", return_value=(self.platform, {})).start()
        self.uid = {k: f"00000000-0000-4000-8000-{v:012}" for v, k in enumerate(("a", "b", "c", "d"), 1)}
        self.old, self.new, self.paths = {}, {}, {}
        self.options = b'music:1\r\nresourcePacks:["alpha","file/Old Pack.zip","beta"]\r\nincompatibleResourcePacks:["file/Old Pack.zip"]\r\n'
        (self.profile / "options.txt").write_bytes(self.options)
        self.third = archive("other", "2")
        (self.mods / "Other.jar").write_bytes(self.third)
        for n in (1, 3):
            for k in self.uid:
                pack = k == "c"
                filename = ("Old Pack" if n == 1 else "New Pack") + ".zip" if pack else f"{k}{n}.jar"
                data = archive(k, str(n), {"b": ">=3"} if k == "a" and n == 3 else {}, pack=pack)
                r = release(filename, str(n), data, n)
                (self.old if n == 1 else self.new)[k] = r
                folder = self.repo / ("resourcepacks" if pack else "projects") / k
                artifacts = folder / "artifacts"
                artifacts.mkdir(parents=True, exist_ok=True)
                self.paths[k] = artifacts
                (artifacts / filename).write_bytes(data)
                if n == 1:
                    dest = (
                        self.packs / filename
                        if pack
                        else self.mods
                        / ("Renamed.jar" if k == "a" else filename + (".disabled" if k == "d" else ""))
                    )
                    dest.write_bytes(data)
                m = {
                    "identity": {"uuid": self.uid[k], "name": k, "project_id": k},
                    "definition": {"lifecycle": "ACTIVE"},
                    "state": {
                        "releases": {"current": r, "accepted": None, "rollback": None},
                        "milestone": "Fixture",
                        "validation": {"runtime": "RUNTIME_UNTESTED"},
                    },
                }
                save(folder / "WORKBENCH_STATUS.json", m)
            self.baseline = {self.uid[k]: dashboard.canonical_release_identity(self.old[k]) for k in ("a", "b")}
            save(self.repo / "WORKBENCH_SERVER_STATE.json", {"schema_version": 2, "projects": self.baseline})
            git(self.repo, "add", ".")
            git(self.repo, "commit", "-m", str(n))
        git(
            self.repo,
            "update-ref",
            "refs/remotes/origin/main",
            git(self.repo, "rev-parse", "main").decode().strip(),
        )
        self.engine = Engine(self.repo, self.local, {"instance": str(self.profile)})
        self.refresh()

    def refresh(self):
        self.engine.refresh(False)
        self.server = self.engine.server

    def test_client_batch_historical_identity_pack_order_disabled_and_undo(self):
        e = self.engine
        self.assertEqual(e.items[self.uid["a"]]["client"]["installed"], "C1 · 1")
        self.assertEqual(sum(i["client"]["pending"] for i in e.items.values()), 4)
        with self.assertRaisesRegex(Refused, "depends b"):
            e.client_update([self.uid["a"]], False)
        e.client_update([], False)
        self.assertFalse((self.mods / "Renamed.jar").exists())
        self.assertTrue((self.mods / "d3.jar.disabled").exists())
        self.assertEqual((self.mods / "Other.jar").read_bytes(), self.third)
        self.assertEqual(
            (self.profile / "options.txt").read_bytes(), self.options.replace(b"Old Pack", b"New Pack")
        )
        self.refresh()
        (self.mods / "a3.jar").write_bytes(self.third)
        with self.assertRaises(ValueError):
            e.undo()
        shutil.copyfile(self.paths["a"] / "a3.jar", self.mods / "a3.jar")
        e.undo()
        self.assertEqual((self.profile / "options.txt").read_bytes(), self.options)
        self.assertEqual(digest(self.mods / "Renamed.jar"), self.old["a"]["artifact"]["sha256"])
        self.assertTrue((self.mods / "d1.jar.disabled").exists())

    def test_corrupt_missing_duplicate_and_pins(self):
        e = self.engine
        uid = self.uid["a"]
        e.rule(uid, "client", True, self.old["a"]["artifact"]["sha256"])
        self.assertFalse(e.items[uid]["client"]["pending"])
        e.rule(uid, "client", True, None)
        shutil.copyfile(self.mods / "Renamed.jar", self.mods / "Another.jar")
        self.refresh()
        self.assertIn("Multiple", e.items[uid]["client"]["problem"])
        (self.mods / "Another.jar").unlink()
        p = self.paths["a"] / "a3.jar"
        for missing in (False, True):
            if missing:
                p.unlink()
            else:
                p.write_bytes(b"corrupt")
            self.refresh()
            self.assertTrue(e.items[uid]["client"]["problem"])
            self.assertFalse(e.items[uid]["client"]["pending"])
        self.assertEqual(e.tx.records(), [])

    def test_stored_disabled_copy_keeps_its_launcher_path(self):
        e = self.engine
        record = {
            "mods/d1.jar": {"enabled": False, "missing": False, "materialization_kind": "copy", "locked": False}
        }
        with patch("tools.deployment.engine.quiet_launcher", return_value=(self.platform, record)):
            e.client_update([self.uid["d"]], False)
        self.assertEqual(digest(self.mods / "d1.jar.disabled"), self.new["d"]["artifact"]["sha256"])

    def test_recover_interrupted_multifile_transaction(self):
        e = self.engine
        with patch.object(e.tx, "restore", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            e.client_update([], False)
        record = e.tx.records()[0]
        rel, pair = next(iter(record["paths"].items()))
        e.tx.restore({rel: pair}, 1)
        self.refresh()
        self.assertEqual(e.tx.records()[0]["status"], "recovered")
        self.assertEqual(e.tx.observe(rel), pair[0])
        self.assertEqual((self.profile / "options.txt").read_bytes(), self.options)

    def test_dirty_worktree_is_not_authority(self):
        path = self.paths["a"].parent / "WORKBENCH_STATUS.json"
        path.write_text("dirty")
        self.refresh()
        self.assertEqual(self.engine.items[self.uid["a"]]["current"], "C3 · 3")
        self.assertEqual(path.read_text(), "dirty")

    def import_matching(self):
        folder = self.base / "server-copy"
        folder.mkdir()
        for k in ("a", "b"):
            shutil.copy(self.paths[k] / f"{k}1.jar", folder)
        shutil.copy(self.mods / "Other.jar", folder)
        self.server.scan(folder)
        self.assertFalse(self.server.confirmed)
        self.server.approve([])
        self.assertTrue(self.server.confirmed)
        return folder

    def test_differential_partial_complete_stale_and_rollback(self):
        e = self.engine
        desired = {self.uid[k]: self.new[k] for k in ("a", "b")}
        s = self.server
        with self.assertRaisesRegex(Refused, "provisional"):
            s.prepare(desired)
        self.import_matching()
        key = s.prepare(desired)
        directory = s.packages / key
        self.assertEqual(sorted(p.name for p in (directory / "Upload").iterdir()), ["a3.jar", "b3.jar"])
        self.assertEqual((directory / "REMOVE.txt").read_text().splitlines(), ["a1.jar", "b1.jar"])
        self.assertEqual(e.catalog.server, self.baseline)

        def publish(base, changes):
            self.assertEqual(e.catalog.server, base)
            return "b" * 40

        e.catalog.publish_server = publish
        # Record only what the owner says really happened, even a partial deployment.
        s.confirm(key, [self.uid["b"]])
        self.assertEqual(s.state["packages"][key]["confirmed"], [self.uid["b"]])
        with self.assertRaisesRegex(Refused, "stale"):
            s.confirm(key, [self.uid["a"]])
        e.catalog.server = s.state["packages"][key]["expected"]
        s.confirm(key, [self.uid["a"]])
        e.catalog.server = s.state["packages"][key]["expected"]
        event = s.state["events"][-1]
        rollback = s.prepare({}, rollback=event["id"])
        self.assertEqual([p.name for p in (s.packages / rollback / "Upload").iterdir()], ["a1.jar"])

    def test_zip_reconciliation_and_ambiguous_records(self):
        s = self.server
        path = self.base / "inventory.zip"
        with zipfile.ZipFile(path, "w") as z:
            for name, k, version in [
                ("renamed.jar", "a", 3),
                ("b1.jar", "b", 1),
                ("duplicate.jar", "b", 3),
                ("d1.jar", "d", 1),
            ]:
                z.write(self.paths[k] / f"{k}{version}.jar", "mods/" + name)
            z.writestr("mods/unknown.jar", self.third)
        report = {r["uid"]: r for r in s.scan(path)}
        self.assertEqual(report[self.uid["a"]]["status"], "Newer installed Canary")
        self.assertEqual(report[self.uid["b"]]["status"], "Unresolved / disabled")
        self.assertEqual(report[self.uid["d"]]["status"], "Previously unrecorded")
        self.assertEqual(s.catalog.server, self.baseline)
        with self.assertRaises(Refused):
            s.approve([self.uid["b"]])
        with patch.object(s.catalog, "publish_server", return_value="b" * 40) as publish:
            s.approve([self.uid["a"]])
            self.assertEqual(publish.call_args.args[1][self.uid["a"]]["artifact"]["filename"], "renamed.jar")
            self.assertFalse(s.confirmed)

    def test_third_party_opt_in_and_full(self):
        s = self.server
        self.import_matching()
        supplied = self.base / "Other2.jar"
        supplied.write_bytes(archive("other", "3"))
        s.add_third(supplied)
        key = s.prepare({self.uid["b"]: self.old["b"]}, full=True, third=True)
        self.assertEqual(sorted(p.name for p in (s.packages / key / "Upload").iterdir()), ["Other2.jar", "b1.jar"])
        self.assertEqual(s.catalog.server, self.baseline)

    def test_pairing_and_redirected_paths(self):
        catalog = self.engine.catalog
        a, b = self.uid["a"], self.uid["b"]
        catalog.projects[a]["identity"]["project_id"] = "matcha-flavoured-data"
        catalog.projects[b]["identity"]["project_id"] = "ribbits-26.2"
        with self.assertRaisesRegex(Refused, "coordinated"):
            check_pairs(catalog, {a: {"canary": 4}, b: {"canary": 28}}, [a])
        check_pairs(catalog, {a: {"canary": 4}, b: {"canary": 30}}, [a, b])
        link = self.local / "redirect"
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/d", "/c", "mklink", "/J", str(link), str(self.mods)], check=True, capture_output=True
            )
        else:
            link.symlink_to(self.mods, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink|junction|reparse"):
            child(link, "Other.jar")

    def test_missing_server_artifact_stays_provisional_and_client_available(self):
        folder = self.import_matching()
        (folder / "a1.jar").unlink()
        report = self.server.scan(folder)
        missing = next(row for row in report if row["uid"] == self.uid["a"])
        self.assertEqual(missing["status"], "Missing recorded artifact")
        self.server.approve([])
        self.assertFalse(self.server.confirmed)
        self.engine.client_update([], False)
        self.assertTrue((self.mods / "a3.jar").is_file())

    def test_path_boundaries_and_bridge(self):
        for name in ("../x.jar", "C:hi.jar", "NUL", "a.jar:stream", "bad\\file", "x."):
            with self.assertRaises(ValueError):
                leaf(name)
        with self.assertRaises(Refused):
            target({"instance": str(self.base)})
        with self.assertRaises(Refused):
            import_path(self.profile / "mods", {})
        with self.assertRaises(Refused):
            self.engine.tx.path("saves/save.jar")
        packet = {"action": "refresh", "args": {}, "session": "secret"}
        trusted = "file:///test"
        validate_message(trusted, packet, "secret", trusted)
        for src, p in [
            ("https://remote", packet),
            (trusted, {**packet, "action": "exec"}),
            (trusted, {**packet, "session": "another"}),
            (trusted, {**packet, "args": {"path": "outside"}}),
        ]:
            with self.assertRaises(Refused):
                validate_message(src, p, "secret", trusted)
        public = dashboard.render_dashboard([])
        private = document("test")
        for text in ("Update eligible client artifacts", "chrome.webview", "desktop.lock", "__SESSION__"):
            self.assertNotIn(text, public)
        self.assertIn("Content-Security-Policy", private)
        self.assertIn("chrome.webview", private)
        self.assertNotIn("unsafe-eval", private)
        self.assertTrue(satisfies("26.2", ">=26.2- <26.3"))
        self.assertFalse(satisfies("26.1", ">=26.2"))


class ServerPublicationTests(unittest.TestCase):
    def test_confirmation_publishes_only_server_state_preserving_dirty_checkout(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            repo = work / "repo"
            repo.mkdir()
            git(repo, "init", "-b", "main")
            project = "projects/horse-immunities/"
            files = [
                "AGENTS.md",
                "README.md",
                "MIGRATION_FREEZE.md",
                "schemas/workbench-status.schema.json",
                "tools/workbench.py",
                "tools/artifact_retention.py",
                ".github/workflows/validate.yml",
            ]
            files.extend(project + name for name in ("WORKBENCH_STATUS.json", "CODEX_LOG.md", "TESTING.md"))
            for name in files:
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, path)
            save(repo / "WORKBENCH_SERVER_STATE.json", {"schema_version": 2, "projects": {}})
            env = {
                key: value
                for who in ("AUTHOR", "COMMITTER")
                for key, value in [(f"GIT_{who}_NAME", "Fixture"), (f"GIT_{who}_EMAIL", "fixture@example.invalid")]
            }
            with patch.dict(os.environ, env):
                git(repo, "add", ".")
                git(repo, "commit", "-m", "Fixture repository")
                remote = work / "bare"
                git(work, "clone", "--bare", str(repo), str(remote))
                git(repo, "remote", "add", "origin", str(remote))
                local = work / "local"
                local.mkdir()
                catalog = Catalog(repo, local)
                uid, manifest = next(iter(catalog.projects.items()))
                release = dashboard.canonical_release_identity(manifest["state"]["releases"]["current"])
                (repo / "README.md").write_text("Keep my edits", "utf-8")
                commit = catalog.publish_server({}, {uid: release})
                self.assertEqual(git(remote, "rev-parse", "main").decode().strip(), commit)
                self.assertEqual(
                    git(remote, "diff", "--name-only", catalog.head, commit).decode().strip(),
                    "WORKBENCH_SERVER_STATE.json",
                )
                self.assertEqual((repo / "README.md").read_text("utf-8"), "Keep my edits")
                self.assertEqual(
                    json.loads(git(remote, "show", "main:WORKBENCH_SERVER_STATE.json"))["projects"], {uid: release}
                )
                with self.assertRaisesRegex(Refused, "Main changed"):
                    catalog.publish_server({}, {uid: release})
