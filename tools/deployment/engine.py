"""Deployment use cases. The WebView receives opaque project/package IDs, never paths."""

import hashlib
import tempfile
from pathlib import Path

from .catalog import Catalog
from .common import child, fingerprint, leaf, load, require, save, target
from .inventory import Scanner, client_inventory, launcher, quiet_launcher, rename_packs
from .planner import check_pairs, check_transition, choose, conflicts, identify, label, metadata, server_side, sha
from .server import Server
from .transactions import Transactions, store_blob


class Engine:
    def __init__(self, repo, local, config):
        self.repo, self.local, self.config = repo, local, config
        self.profile = target(config)
        self.client = child(local, "clients", fingerprint(str(self.profile).casefold())[:24])
        self.client.mkdir(parents=True, exist_ok=True)
        self.tx = Transactions(self.profile, self.client)
        self.scanner = Scanner(local)
        self.message = ""

    def refresh(self, remote=True):
        self.catalog = Catalog(self.repo, self.local, remote, client_backups=self.client)
        self.index = metadata(self.catalog, self.scanner)
        self.server = Server(self.catalog, self.local, self.scanner, self.index)
        self.policy = {side: load(self.policy_path(side), {}) for side in ("client", "server")}
        if any(r["status"] in ("applying", "undoing") for r in self.tx.records()):
            quiet_launcher(self.profile)
            self.tx.recover()
        self.rows = identify(self.catalog, client_inventory(self.profile, self.scanner), self.index)
        self.launch, self.launch_files = launcher(self.profile)
        self.platform = {
            "minecraft": self.launch["game_version"],
            "fabricloader": self.launch["loader_version"],
            "java": "25",
        }
        self.scanner.flush()
        # Remember positive initial enrollment even if a later scan finds the file absent.
        for side in ("client", "server"):
            prior = dict(self.policy[side])
            for u in self.catalog.projects:
                installed = any(r["uid"] == u for r in self.rows)
                if side == "server":
                    installed = u in self.catalog.server and self.server_applicable(u)
                if installed:
                    self.policy[side].setdefault(u, {"enrolled": True, "pin": None})
            if prior != self.policy[side]:
                save(self.policy_path(side), self.policy[side])
        self.plan()

    def policy_path(self, side):
        require(side in ("client", "server"), "Unknown deployment side.")
        return child(self.client if side == "client" else self.local, side + "-enrollment.json")

    def server_applicable(self, uid):
        current = self.catalog.projects[uid]["state"]["releases"]["current"]
        exact = self.index[2].get(uid) or next(
            (r for r in self.rows if r["uid"] == uid and r["sha"] == sha(current)), None
        )
        return server_side(self.catalog, uid, exact)

    def plan(self):
        self.items = {}
        for u, m in self.catalog.projects.items():
            ident = m["identity"]
            current = m["state"]["releases"]["current"]
            related = [r for r in self.rows if u in r["matches"]]
            installed, ambiguity = choose(related)
            meta = self.index[2].get(u)
            server_ok = self.server_applicable(u)
            item = {
                "uid": u,
                "slug": ident["project_id"],
                "name": ident["name"],
                "acronym": ident.get("acronym", ""),
                "current": label(current),
                "summary": (current or {}).get("summary") or "",
                "runtime": m["state"]["validation"]["runtime"],
                "evidence": m["state"]["milestone"],
                "server_ok": server_ok,
                "pack": self.catalog.paths[u].parts[0] == "resourcepacks",
                "history": [],
                "files": [r["name"] for r in related],
                "current_sha": sha(current),
            }
            for key, r in self.catalog.history.get(u, {}).items():
                path = child(self.repo, *self.catalog.paths[u].parts, "artifacts", r["artifact"]["filename"])
                if path.is_file() or any(
                    child(root, "blobs", key).is_file() for root in (self.local, self.client)
                ):
                    item["history"].append({"sha": key, "label": label(r), "filename": r["artifact"]["filename"]})
            base = self.catalog.server.get(u)
            for side, default in (
                ("client", any(r["uid"] == u for r in related)),
                ("server", bool(base) and server_ok),
            ):
                rule = self.policy[side].get(u, {})
                enabled = rule.get("enrolled", default)
                pin = rule.get("pin")
                desired = self.catalog.history.get(u, {}).get(pin) if pin else current
                old = (
                    (self.catalog.history[u].get(installed["sha"]) if installed else None)
                    if side == "client"
                    else base
                )
                problem = ""
                if side == "client":
                    problem = ambiguity
                    if meta and meta["mods"] and meta["mods"][0].get("environment") == "server":
                        problem = "Dedicated-server-only mod."
                elif not server_ok:
                    problem = (
                        "Client only"
                        if meta or item["pack"] or installed and installed["sha"] == sha(current)
                        else "Unverified server applicability"
                    )
                if not sha(desired):
                    problem = problem or "No finalized artifact."
                elif not pin and not meta:
                    problem = problem or "Current artifact missing, corrupted or unreadable."
                if pin and not any(h["sha"] == pin for h in item["history"]):
                    problem = problem or "Pinned artifact unavailable."
                runtime = (
                    (desired or {}).get("runtime", "Historical runtime evidence unavailable")
                    if pin
                    else item["runtime"]
                )
                item[side] = {
                    "enrolled": enabled,
                    "policy": "Enrolled" if enabled else "Excluded" if rule else "Unused",
                    "pinned": pin,
                    "installed": label(old),
                    "old_sha": sha(old),
                    "runtime": runtime,
                    "desired": label(desired),
                    "sha": sha(desired),
                    "problem": problem,
                    "pending": bool(enabled and sha(desired) and sha(old) != sha(desired) and not problem),
                }
            item["disabled"] = bool(installed and not installed["enabled"])
            item["installed_file"] = installed["name"] if installed else None
            self.items[u] = item
        projected = list(self.rows)
        for u, item in self.items.items():
            if item["client"]["pending"] and u in self.index[2] and not item["client"]["pinned"]:
                projected = [r for r in projected if not (r["uid"] == u and r["name"] == item["installed_file"])]
                projected.append({**self.index[2][u], "enabled": not item["disabled"], "uid": u})
        problems = conflicts(projected, self.platform)
        for u, item in self.items.items():
            meta = self.index[2].get(u) or {}
            ids = {m["id"] for m in meta.get("mods", [])}
            item["warnings"] = sorted(msg for mod_id, msg in problems if mod_id in ids)
            if item["slug"] in ("matcha-flavoured-data", "ribbits-26.2") and item["client"]["pending"]:
                item["warnings"].append("Deploy Matcha Flavoured Data C4 and Mynx Ribbits C30 together.")
            if (
                item["slug"] == "rooted-dirt-qol"
                and len([r for r in self.rows if r["uid"] == u and r["enabled"]]) > 1
            ):
                item["warnings"].append("Craftable Rooted Dirt and Rooted Dirt QoL are both enabled.")

    def view(self):
        return {
            "head": self.catalog.head,
            "stale": self.catalog.stale,
            "profile": self.profile.name,
            "confirmed": self.server.confirmed,
            "items": sorted(
                self.items.values(),
                key=lambda i: (not i["client"]["pending"], not i["server"]["pending"], i["name"].casefold()),
            ),
            "message": self.message,
            "inventory": [
                {k: r[k] for k in ("name", "kind", "enabled", "sha", "error", "uid", "pack")} for r in self.rows
            ],
            "review": self.server.state.get("review"),
            "server_inventory": [
                {**{k: r[k] for k in ("name", "kind", "enabled", "sha")}, "mod": r["mods"][0] if r["mods"] else {}}
                for r in self.server.state["inventory"]
            ],
            "packages": [
                {
                    "id": key,
                    "at": entry["manifest"]["at"],
                    "confirmed": entry["confirmed"],
                    "changes": entry["manifest"]["changes"],
                }
                for key, entry in self.server.state.get("packages", {}).items()
            ],
            "third": [e["new"]["artifact"]["filename"] for e in self.server.state.get("third", [])],
            "history": sorted(
                self.tx.records() + self.server.state["events"],
                key=lambda r: r.get("at") or r["started"],
                reverse=True,
            ),
        }

    def rule(self, uid, side, enrolled, pin):
        require(uid in self.items and type(enrolled) is bool, "Invalid enrollment.")
        path = self.policy_path(side)
        require(
            not enrolled or side != "server" or self.items[uid]["server_ok"], "Client-only or unverified project."
        )
        require(
            pin is None or any(h["sha"] == pin for h in self.items[uid]["history"]), "Unknown retained release."
        )
        self.policy[side][uid] = {"enrolled": enrolled, "pin": pin}
        save(path, self.policy[side])
        self.plan()

    def selection(self, ids, side, full, acknowledge):
        require(
            isinstance(ids, list) and len(ids) == len(set(ids)) and set(ids) <= self.items.keys(),
            "Invalid project selection.",
        )
        use = ids or [
            u for u, item in self.items.items() if item[side]["enrolled"] and (full or item[side]["pending"])
        ]
        result = {}
        for u in use:
            item = self.items[u]
            s = item[side]
            require(s["enrolled"] and not s["problem"], item["name"] + " · " + (s["problem"] or "Excluded"))
            if not full and not s["pending"]:
                continue
            require(
                "FAIL" not in s["runtime"] or acknowledge is True,
                "Review the known runtime failure for " + item["name"],
            )
            result[u] = self.catalog.history[u][s["sha"]]
        return result

    def client_update(self, ids, acknowledge):
        target(self.config)
        _, files = quiet_launcher(self.profile)
        changes = self.selection(ids, "client", False, acknowledge)
        entries, identities, renames = {}, [], {}
        prospective = list(self.rows)
        final = {u: self.catalog.history.get(u, {}).get(it["client"]["old_sha"]) for u, it in self.items.items()}
        touched = set()
        for uid, release in changes.items():
            item = self.items[uid]
            directory = "resourcepacks" if item["pack"] else "mods"
            old = next((r for r in self.rows if r["uid"] == uid and r["name"] == item["installed_file"]), None)
            name = release["artifact"]["filename"]
            require(name.lower().endswith(".zip" if item["pack"] else ".jar"), "Incorrect replacement type.")
            src = self.catalog.retained(uid, release)
            row = self.scanner.file(src, item["pack"], fresh=True)
            require(not row["error"] and row["sha"] == sha(release), "Invalid replacement for " + name)
            enabled = old["enabled"] if old else not item["pack"]
            previous = None
            if old:
                previous = directory + "/" + old["name"]
                record = files.get(previous.removesuffix(".disabled").casefold())
                if record:
                    require(not record["locked"], "Unlock this file in Modrinth: " + old["name"])
                    require(
                        bool(record["enabled"]) != old["disabled"] or record["missing"],
                        "Launcher enabled state changed.",
                    )
                    if record["materialization_kind"] and old["disabled"]:
                        # Modrinth restores missing disabled store files. Replace this copy atomically in place.
                        name = old["name"].removesuffix(".disabled")
                if old["disabled"]:
                    name += ".disabled"
                prospective.remove(old)
            dest = directory + "/" + leaf(name)
            destination_record = files.get(dest.removesuffix(".disabled").casefold())
            require(not destination_record or not destination_record["locked"], "Destination locked by Modrinth.")
            if previous and previous != dest:
                require(previous not in entries, "Overlapping artifact replacements.")
                entries[previous] = [old["sha"], None]
                if item["pack"]:
                    renames["file/" + old["name"]] = "file/" + name
            require(dest not in entries, "Duplicate destination " + dest)
            prior = old["sha"] if previous == dest else None
            dormant = next(
                (
                    r
                    for r in prospective
                    if item["pack"]
                    and r["uid"] == uid
                    and not r["enabled"]
                    and r["name"] == name
                    and r["sha"] == row["sha"]
                ),
                None,
            )
            if dormant:
                prospective.remove(dormant)
                prior = dormant["sha"]
            require(self.tx.observe(dest) == prior, "Destination already exists or changed: " + dest)
            entries[dest] = [prior, row["sha"]]
            store_blob(self.client, src, row["sha"])
            row.update(name=name, enabled=enabled, disabled=name.endswith(".disabled"), uid=uid)
            prospective.append(row)
            if enabled and row["mods"]:
                touched.add(row["mods"][0]["id"])
            final[uid] = release
            identities.append(
                {
                    "key": uid,
                    "old": self.catalog.history[uid].get(old["sha"]) if old else None,
                    "new": release,
                    "previous": previous,
                    "destination": dest,
                }
            )
        check_pairs(self.catalog, final, changes)
        check_transition(self.rows, prospective, touched, self.platform)
        if renames:
            path = child(self.profile, "options.txt")
            before = path.read_bytes()
            after = rename_packs(before, renames)
            if after != before:
                with tempfile.NamedTemporaryFile(dir=self.client, delete=False) as out:
                    out.write(after)
                try:
                    new = hashlib.sha256(after).hexdigest()
                    store_blob(self.client, Path(out.name), new)
                    entries["options.txt"] = [hashlib.sha256(before).hexdigest(), new]
                finally:
                    Path(out.name).unlink()
        quiet_launcher(self.profile)
        self.tx.deploy(entries, identities)
        self.message = f"Verified {len(changes)} client changes."

    def undo(self):
        target(self.config)
        _, files = quiet_launcher(self.profile)
        record = self.tx.last()
        prospective = list(self.rows)
        final = {u: self.catalog.history.get(u, {}).get(i["client"]["old_sha"]) for u, i in self.items.items()}
        touched = set()
        for c in record["changes"]:
            uid = c["key"]
            row = next(
                (r for r in prospective if r["uid"] == uid and r["name"] == c["destination"].split("/")[1]), None
            )
            require(row, "Installed deployment changed.")
            require(
                not any(
                    files.get(rel.removesuffix(".disabled").casefold(), {}).get("locked")
                    for rel in (c["destination"], c["previous"])
                    if rel
                ),
                "Unlock the affected file in Modrinth.",
            )
            prospective.remove(row)
            if c["old"]:
                blob = child(self.client, "blobs", sha(c["old"]))
                previous = self.scanner.file(blob, row["pack"], fresh=True)
                previous.update(enabled=row["enabled"], name=c["previous"].split("/")[1])
                prospective.append(previous)
                if previous["mods"] and previous["enabled"]:
                    touched.add(previous["mods"][0]["id"])
            final[uid] = c["old"]
        check_pairs(self.catalog, final, [c["key"] for c in record["changes"]])
        check_transition(self.rows, prospective, touched, self.platform)
        self.tx.undo(record)
        self.message = "Client batch undone. World data is outside this backup."
