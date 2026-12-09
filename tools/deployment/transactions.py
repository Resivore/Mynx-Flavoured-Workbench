"""Write-ahead file transactions. Each path can only transition between two verified hashes."""

import os
import shutil
import tempfile
import uuid

from .common import child, digest, load, now, plain, require, save


def store_blob(local, path, expected):
    dest = child(local, "blobs", expected)
    if dest.exists():
        require(digest(dest) == expected, "A rollback blob is corrupt.")
        return dest
    dest.parent.mkdir(exist_ok=True)
    copy_verified(path, dest, expected)
    return dest


def copy_verified(source, dest, expected):
    fd, name = tempfile.mkstemp(dir=plain(dest.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as out, plain(source).open("rb") as inp:
            shutil.copyfileobj(inp, out, 1024**2)
            out.flush()
            os.fsync(out.fileno())
        from pathlib import Path

        require(digest(Path(name)) == expected, "File changed while staging " + source.name)
        os.replace(name, plain(dest))
    finally:
        if os.path.exists(name):
            os.unlink(name)


class Transactions:
    def __init__(self, profile, local):
        self.profile, self.local = profile, local
        self.folder = child(local, "transactions")
        self.folder.mkdir(exist_ok=True)

    def path(self, rel):
        parts = rel.split("/")
        require(
            parts == ["options.txt"]
            or len(parts) == 2
            and (
                (parts[0] == "mods" and parts[1].lower().removesuffix(".disabled").endswith(".jar"))
                or (parts[0] == "resourcepacks" and parts[1].lower().removesuffix(".disabled").endswith(".zip"))
            ),
            "Unexpected transaction path.",
        )
        return child(self.profile, *parts)

    def records(self):
        return sorted([load(p) for p in self.folder.glob("*.json")], key=lambda r: r["started"])

    def record(self, record, status):
        record.update(status=status, updated=now())
        save(child(self.folder, record["id"] + ".json"), record)

    def observe(self, rel):
        path = self.path(rel)
        return digest(path) if path.exists() else None

    def restore(self, entries, direction):
        # Refuse drift before touching any file and recheck immediately before each write.
        for rel, pair in entries.items():
            require(self.observe(rel) in pair, "Manual change detected at " + rel)
            value = pair[direction]
            if value:
                require(digest(child(self.local, "blobs", value)) == value, "Backup verification failed.")
        for rel, pair in entries.items():
            actual = self.observe(rel)
            require(actual in pair, "File changed during transaction: " + rel)
            value = pair[direction]
            if actual == value:
                continue
            path = self.path(rel)
            if value is None:
                path.unlink()
            else:
                copy_verified(child(self.local, "blobs", value), path, value)
        require(
            all(self.observe(k) == v[direction] for k, v in entries.items()),
            "Post-deployment verification failed.",
        )

    def recover(self):
        for record in self.records():
            if record["status"] in ("applying", "undoing"):
                self.restore(record["paths"], 0 if record["status"] == "applying" else 1)
                self.record(record, "recovered" if record["status"] == "applying" else "deployed")

    def deploy(self, entries, identities):
        require(entries, "No eligible client changes.")
        for rel, (old, new) in entries.items():
            require(self.observe(rel) == old, "Inventory changed at " + rel)
            if old:
                store_blob(self.local, self.path(rel), old)
            if new:
                require(digest(child(self.local, "blobs", new)) == new, "Replacement verification failed.")
        record = {"id": uuid.uuid4().hex, "started": now(), "paths": entries, "changes": identities}
        self.record(record, "applying")
        try:
            self.restore(entries, 1)
        except Exception:
            self.restore(entries, 0)
            self.record(record, "recovered")
            raise
        self.record(record, "deployed")
        return record

    def last(self):
        records = [r for r in self.records() if r["status"] == "deployed"]
        require(records, "No client deployment to undo.")
        return records[-1]

    def undo(self, record):
        for rel, pair in record["paths"].items():
            require(self.observe(rel) == pair[1], "Manual change detected at " + rel)
        self.record(record, "undoing")
        try:
            self.restore(record["paths"], 0)
        except Exception:
            self.restore(record["paths"], 1)
            self.record(record, "deployed")
            raise
        self.record(record, "undone")
