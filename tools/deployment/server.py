"""Local observation, review and packages; the only remote write is confirmed Git state."""

import os
import tempfile
import uuid
import zipfile
from pathlib import Path

from tools.workbench_dashboard import canonical_release_identity

from .common import child, digest, fingerprint, import_path, leaf, load, now, require, save
from .inventory import server_inventory
from .planner import check_pairs, check_transition, identify, server_side, sha
from .transactions import copy_verified, store_blob


class Server:
    def __init__(self, catalog, local, scanner, index):
        self.catalog, self.local, self.scanner, self.index = catalog, local, scanner, index
        self.path = child(local, "server.json")
        self.state = load(self.path, {"baseline": None, "events": [], "inventory": [], "review": None})
        self.packages = child(local, "packages")
        self.packages.mkdir(exist_ok=True)

    @property
    def confirmed(self):
        return self.state["baseline"] == fingerprint(self.catalog.server)

    def commit(self):
        save(self.path, self.state)

    def scan(self, path):
        rows = identify(self.catalog, server_inventory(path, self.scanner), self.index)
        matches = {}
        for r in rows:
            for uid in r["matches"]:
                matches.setdefault(uid, []).append(r)
        report = []
        for uid in sorted(set(matches) | set(self.catalog.server)):
            if self.catalog.paths[uid].parts[0] == "resourcepacks":
                continue  # A mods-folder inventory cannot establish resource-pack absence.
            old = self.catalog.server.get(uid)
            found = matches.get(uid, [])
            active = [r for r in found if r["enabled"]]
            obs = active[0] if len(active) == 1 else None
            new = None
            if not found:
                status = "Missing recorded artifact"
            elif not obs or not obs["uid"] or obs["error"] or any(not r["uid"] for r in found):
                status = "Unresolved / disabled"
            else:
                r = self.catalog.history[uid][obs["sha"]]
                new = {"version": r["version"], "artifact": {"filename": obs["name"], "sha256": obs["sha"]}}
                if old and old.get("artifact") == new["artifact"]:
                    status = "Matches record"
                    new = old
                elif old is None:
                    status = "Previously unrecorded"
                else:
                    recorded = self.catalog.history[uid].get(sha(old), {})
                    a, b = r.get("canary"), recorded.get("canary")
                    status = (
                        "Older installed Canary"
                        if a and b and a < b
                        else "Newer installed Canary"
                        if a and b and a > b
                        else "Differs from record"
                    )
            report.append(
                {"uid": uid, "status": status, "old": old, "new": new, "files": [r["name"] for r in found]}
            )
        self.state.update(
            baseline=None,
            review={"base": self.catalog.server, "at": now(), "report": report},
            inventory=rows,
            inventory_source=str(path),
            third=[],
        )
        self.commit()
        return report

    def approve(self, selected, manual=False):
        review = self.state.get("review")
        changes = {}
        if not manual:
            require(
                review and review["base"] == self.catalog.server, "Inventory review is stale. Import it again."
            )
            corrections = {
                r["uid"]: r
                for r in review["report"]
                if r["old"] != r["new"] and r["status"] != "Unresolved / disabled"
            }
            require(set(selected) <= corrections.keys(), "Invalid reconciliation selection.")
            changes = {u: corrections[u]["new"] for u in selected}
        base = self.catalog.server.copy()
        head = self.catalog.publish_server(base, changes) if changes else self.catalog.head
        for u, r in changes.items():
            if r:
                base[u] = r
            else:
                base.pop(u, None)
        if manual:
            self.state.update(review=None, inventory=[], inventory_source=None, third=[])
        elif review:
            # Unapproved discrepancies stay provisional. An explicit manual confirmation is separate.
            for row in review["report"]:
                if row["uid"] in changes:
                    row.update(old=row["new"], status="Matches record")
            review["base"] = base
        settled = manual or all(r["status"] == "Matches record" for r in review["report"])
        self.state.update(baseline=fingerprint(base) if settled else None)
        self.state["events"].append(
            {
                "at": now(),
                "action": "Baseline confirmed" if settled else "Corrections recorded",
                "changes": changes,
                "commit": head,
            }
        )
        self.commit()

    def add_third(self, path):
        require(self.confirmed and self.state["inventory"], "Reconcile a fresh server inventory first.")
        require(path.suffix.lower() == ".jar", "Choose a manually supplied server JAR.")
        r = self.scanner.file(path, fresh=True)
        identify(self.catalog, [r], self.index)
        require(
            r["kind"] == "Third party" and r["mods"] and r["mods"][0].get("environment") != "client",
            "A recognized third-party server-capable JAR is required.",
        )
        mid = r["mods"][0]["id"]
        matches = [
            v
            for v in self.state["inventory"]
            if v["kind"] == "Third party" and v["enabled"] and v["mods"] and v["mods"][0]["id"] == mid
        ]
        require(
            len(matches) == 1 and matches[0]["sha"] != r["sha"], "No unique changed server baseline for " + mid
        )
        self.retain_observed(observed_identity(matches[0]))
        store_blob(self.local, path, r["sha"])
        entry = {
            "key": "third:" + mid,
            "old": observed_identity(matches[0]),
            "new": observed_identity(r),
            "summary": "Manually supplied replacement",
            "row": r,
        }
        self.state["third"] = [e for e in self.state.get("third", []) if e["key"] != entry["key"]] + [entry]
        self.commit()

    def retain_observed(self, release):
        """Retain a superseded file only when the reviewed local copy still supplies its exact bytes."""
        source = self.state.get("inventory_source")
        if not source or not sha(release):
            return
        name = leaf(release["artifact"]["filename"])
        try:
            path = import_path(source, {})
        except FileNotFoundError:
            return
        if path.is_dir():
            artifact = child(path, name)
            if artifact.is_file() and digest(artifact) == sha(release):
                store_blob(self.local, artifact, sha(release))
        elif path.is_file() and path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as z:
                entries = [i for i in z.infolist() if i.filename.split("/")[-1] == name]
                if len(entries) == 1 and entries[0].file_size <= 512 * 1024**2:
                    with tempfile.TemporaryDirectory(dir=self.local) as stage:
                        artifact = child(Path(stage), name)
                        artifact.write_bytes(z.read(entries[0]))
                        if digest(artifact) == sha(release):
                            store_blob(self.local, artifact, sha(release))

    def prepare(self, desired, full=False, third=False, rollback=None):
        require(self.confirmed, "Confirm or reconcile the provisional server baseline first.")
        changes = []
        third_changes = self.state.get("third", []) if third else []
        if rollback:
            event = next((e for e in self.state["events"] if e.get("id") == rollback), None)
            require(event and event["action"] == "Deployment confirmed", "Unknown server deployment.")
            for change in event["changes"]:
                uid = change["key"]
                if uid.startswith("third:"):
                    reverse = change["old"]
                    require(
                        reverse and any(r["sha"] == sha(change["new"]) for r in self.state["inventory"]),
                        "Third-party server baseline changed.",
                    )
                    source = child(self.local, "blobs", sha(reverse))
                    require(
                        source.is_file() and digest(source) == sha(reverse), "Prior third-party bytes unavailable."
                    )
                    row = self.scanner.file(source)
                    row["name"] = reverse["artifact"]["filename"]
                    third_changes = [
                        *third_changes,
                        {
                            "key": uid,
                            "old": change["new"],
                            "new": reverse,
                            "row": row,
                            "summary": "Restore " + row["name"],
                        },
                    ]
                    continue
                require(self.catalog.server.get(uid) == change["new"], "Server changed since this deployment.")
                desired[uid] = change["old"]
        observed = self.state["inventory"]
        before = list(observed)
        if not observed:
            for uid, recorded in self.catalog.server.items():
                if not sha(recorded) or self.catalog.paths[uid].parts[0] != "projects":
                    continue
                try:
                    path = self.catalog.retained(uid, recorded)
                except ValueError:
                    continue
                row = self.scanner.file(path)
                if row["mods"]:
                    before.append({**row, "name": recorded["artifact"]["filename"], "uid": uid, "enabled": True})
        prospective = list(before)
        sources = {}
        final = {u: self.catalog.history.get(u, {}).get(sha(r), r) for u, r in self.catalog.server.items()}
        for uid, release in desired.items():
            old = self.catalog.server.get(uid)
            new = canonical_release_identity(release)
            if old == new and not full:
                continue
            require(not old or sha(old), "Reconcile the old server artifact before replacing it.")
            if old and old != new:
                self.retain_observed(old)
            if release:
                source = self.catalog.retained(uid, release)
                row = self.scanner.file(source, fresh=True)
                require(
                    not row["error"] and server_side(self.catalog, uid, row),
                    "Artifact cannot run on a dedicated server.",
                )
                sources[uid] = source
                row.update(name=new["artifact"]["filename"], enabled=True, uid=uid)
                prospective = [v for v in prospective if v.get("uid") != uid or not v["enabled"]] + [row]
            else:
                prospective = [v for v in prospective if v.get("uid") != uid or not v["enabled"]]
            final[uid] = self.catalog.history[uid].get(sha(release), release)
            changes.append(
                {
                    "key": uid,
                    "old": old,
                    "new": new,
                    "summary": (release or {}).get("summary")
                    or ("Rollback" if rollback else self.catalog.projects[uid]["identity"]["name"]),
                }
            )
        check_pairs(self.catalog, final, desired)
        for entry in third_changes:
            key = entry["key"]
            sources[key] = child(self.local, "blobs", sha(entry["new"]))
            changes.append({k: entry[k] for k in ("key", "old", "new", "summary")})
            prospective = [r for r in prospective if r["sha"] != sha(entry["old"])] + [
                {**entry["row"], "kind": "Third party", "uid": None, "enabled": True}
            ]
        require(changes, "No selected changes to package.")
        touched = {
            r["mods"][0]["id"]
            for r in prospective
            if r["mods"] and any(r["sha"] == sha(c["new"]) for c in changes)
        }
        # A mods-folder scan cannot identify the server's Java or Loader version.
        environment = {"minecraft": "26.2", "java": None, "fabricloader": None}
        known_ids = set(self.index[0]) | {m["id"] for r in before for m in r["mods"]}
        check_transition(
            before, prospective, touched, environment, "server", partial=not observed, known_ids=known_ids
        )
        existing = {r["name"].casefold(): r["sha"] for r in observed}
        existing.update(
            {r["artifact"]["filename"].casefold(): sha(r) for r in self.catalog.server.values() if sha(r)}
        )
        names = set()
        remove = []
        for c in changes:
            old = c["old"] and c["old"]["artifact"]
            new = c["new"] and c["new"]["artifact"]
            if old and (not new or old["filename"] != new["filename"]):
                remove.append(leaf(old["filename"]))
            if new:
                n = leaf(new["filename"]).casefold()
                require(
                    n not in names and existing.get(n) in (None, sha(c["old"]), sha(c["new"])),
                    "Conflicting server filename: " + n,
                )
                names.add(n)
        require(not names.intersection(n.casefold() for n in remove), "Upload and removal filenames overlap.")
        key = uuid.uuid4().hex
        manifest = {
            "id": key,
            "at": now(),
            "baseline": self.catalog.server,
            "source": self.catalog.head,
            "mode": "Full enrolled Workbench" if full else "Differential",
            "changes": changes,
        }
        with tempfile.TemporaryDirectory(dir=self.local) as stage:
            package = Path(stage) / key
            upload = package / "Upload"
            upload.mkdir(parents=True)
            for c in changes:
                if c["new"]:
                    a = c["new"]["artifact"]
                    copy_verified(sources[c["key"]], child(upload, a["filename"]), a["sha256"])
                    store_blob(self.local, sources[c["key"]], a["sha256"])
            (package / "REMOVE.txt").write_text("".join(x + "\n" for x in remove), "utf-8")
            (package / "CHANGELOG.txt").write_text("\n".join(c["summary"] for c in changes) + "\n", "utf-8")
            save(package / "deployment.json", manifest)
            os.rename(package, child(self.packages, key))
        self.state.setdefault("packages", {})[key] = {
            "manifest": manifest,
            "confirmed": [],
            "expected": self.catalog.server,
            "observed": fingerprint(observed),
        }
        self.state["events"].append({"at": now(), "action": "Package prepared", "package": key})
        self.commit()
        return key

    def confirm(self, key, selected):
        package = self.state.get("packages", {}).get(key)
        require(
            self.confirmed
            and package
            and package["expected"] == self.catalog.server
            and package["observed"] == fingerprint(self.state["inventory"]),
            "Package baseline is stale.",
        )
        manifest = package["manifest"]
        folder = child(self.packages, key)
        require(load(child(folder, "deployment.json")) == manifest, "Package manifest changed.")
        uploads, removes = set(), []
        for c in manifest["changes"]:
            old = (c["old"] or {}).get("artifact")
            new = (c["new"] or {}).get("artifact")
            if new:
                uploads.add(new["filename"])
            if old and (not new or new["filename"] != old["filename"]):
                removes.append(old["filename"])
        require(
            {p.name for p in child(folder, "Upload").iterdir()} == uploads
            and child(folder, "REMOVE.txt").read_text("utf-8").splitlines() == removes,
            "Package upload or removal list changed.",
        )
        changes = [c for c in manifest["changes"] if c["key"] in selected]
        require(
            changes and len(changes) == len(selected) and not set(selected).intersection(package["confirmed"]),
            "Select unconfirmed changes from this package.",
        )
        updated = list(self.state["inventory"])
        for c in changes:
            if c["old"]:
                updated = [r for r in updated if r["sha"] != sha(c["old"]) or not r["enabled"]]
            if c["new"]:
                path = child(folder, "Upload", c["new"]["artifact"]["filename"])
                require(digest(path) == sha(c["new"]), "Package bytes changed: " + path.name)
                r = self.scanner.file(path, fresh=True)
                r.update(enabled=True)
                updated.extend(identify(self.catalog, [r], self.index))
        canonical = {
            c["key"]: c["new"]
            for c in changes
            if c["key"] in self.catalog.projects and self.catalog.server.get(c["key"]) != c["new"]
        }
        head = self.catalog.publish_server(self.catalog.server, canonical) if canonical else self.catalog.head
        expected = {**self.catalog.server, **canonical}
        expected = {k: v for k, v in expected.items() if v is not None}
        package.update(
            expected=expected, observed=fingerprint(updated) if self.state["inventory"] else fingerprint([])
        )
        package["confirmed"].extend(selected)
        if self.state["inventory"]:
            self.state["inventory"] = updated
        self.state["third"] = [e for e in self.state.get("third", []) if e["key"] not in selected]
        self.state.update(baseline=fingerprint(expected), review=None)
        self.state["events"].append(
            {
                "id": uuid.uuid4().hex,
                "at": now(),
                "action": "Deployment confirmed",
                "package": key,
                "commit": head,
                "changes": changes,
            }
        )
        self.commit()


def observed_identity(row):
    return {"version": row["mods"][0]["version"], "artifact": {"filename": row["name"], "sha256": row["sha"]}}
