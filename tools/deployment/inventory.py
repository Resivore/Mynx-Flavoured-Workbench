"""Hash actual files, read Fabric capabilities and preserve pack selection order."""

import hashlib
import io
import json
import re
import sqlite3
import zipfile

from .common import child, leaf, load, plain, require, save


def fabric(stream, depth=0, budget=None):
    if budget is None:
        budget = [256 * 1024**2]
    require(depth <= 5, "Too many nested JAR levels.")
    with zipfile.ZipFile(stream) as z:
        names = z.namelist()
        if "fabric.mod.json" not in names:
            return []
        require(
            names.count("fabric.mod.json") == 1 and z.getinfo("fabric.mod.json").file_size < 2**20,
            "Ambiguous Fabric metadata.",
        )
        m = json.loads(z.read("fabric.mod.json").decode("utf-8-sig"), strict=False)
        require(
            isinstance(m, dict) and isinstance(m.get("id"), str) and isinstance(m.get("version"), str),
            "Invalid Fabric identity.",
        )
        aliases = m.get("provides", [])
        require(isinstance(aliases, list) and all(isinstance(a, str) for a in aliases), "Invalid Fabric aliases.")
        for kind in ("depends", "breaks", "conflicts"):
            specs = m.get(kind, {})
            require(
                isinstance(specs, dict)
                and all(
                    isinstance(v, str) or isinstance(v, list) and all(isinstance(t, str) for t in v)
                    for v in specs.values()
                ),
                "Invalid Fabric dependency metadata.",
            )
        row = {
            k: m[k]
            for k in ("id", "version", "environment", "provides", "depends", "breaks", "conflicts")
            if k in m
        }
        result = [row]
        for entry in m.get("jars", []):
            info = z.getinfo(entry["file"])
            budget[0] -= info.file_size
            require(budget[0] >= 0, "Nested JARs exceed inventory limit.")
            result.extend(fabric(io.BytesIO(z.read(info)), depth + 1, budget))
        return result


def inspect_file(stream, name, pack=False):
    disabled = name.lower().endswith(".disabled")
    row = {
        "name": leaf(name),
        "disabled": disabled,
        "sha": hashlib.file_digest(stream, "sha256").hexdigest(),
        "mods": [],
        "error": "",
        "pack": pack,
    }
    stream.seek(0)
    try:
        if pack:
            with zipfile.ZipFile(stream) as archive:
                require(archive.getinfo("pack.mcmeta").file_size < 2**20, "Pack metadata too large.")
                require(
                    "pack" in json.loads(archive.read("pack.mcmeta").decode("utf-8-sig")), "Invalid resource pack."
                )
        else:
            row["mods"] = fabric(stream)
            if not row["mods"]:
                row["error"] = "No Fabric identity"
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
        row["error"] = str(exc)
    return row


class Scanner:
    def __init__(self, local):
        self.path = child(local, "metadata-cache.json")
        self.cache = load(self.path, {})
        self.dirty = False

    def file(self, path, pack=False, fresh=False):
        plain(path)
        st = path.stat()
        stamp = [2, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
        key = str(path)
        old = self.cache.get(key, {})
        if not fresh and old.get("stamp") == stamp:
            return old["row"].copy()
        with path.open("rb") as stream:
            row = inspect_file(stream, path.name, pack)
        require(
            path.stat().st_mtime_ns == st.st_mtime_ns and path.stat().st_size == st.st_size,
            path.name + " changed during inspection.",
        )
        self.cache[key] = {"stamp": stamp, "row": row}
        self.dirty = True
        return row.copy()

    def flush(self):
        if self.dirty:
            save(self.path, self.cache)
            self.dirty = False


def pack_options(data):
    options = {}
    for line in data.decode("utf-8-sig").splitlines():
        key, _, value = line.partition(":")
        if key in ("resourcePacks", "incompatibleResourcePacks"):
            require(key not in options, "Duplicate pack options.")
            options[key] = json.loads(value)
            require(
                isinstance(options[key], list) and all(isinstance(v, str) for v in options[key]),
                "Invalid Minecraft pack order.",
            )
    return options


def rename_packs(data, mapping):
    options = pack_options(data)
    require("resourcePacks" in options, "Minecraft pack selection is unavailable.")
    for key, values in options.items():
        updated = [mapping.get(v, v) for v in values]
        if values != updated:
            require(len(updated) == len(set(updated)), "Replacement would duplicate a selected pack.")
            value = json.dumps(updated, ensure_ascii=False, separators=(",", ":")).encode()
            data = re.sub(
                rb"(?m)^(?:\xef\xbb\xbf)?" + key.encode() + rb":[^\r\n]*",
                lambda m, replacement=value: m[0].split(b":", 1)[0] + b":" + replacement,
                data,
            )
    return data


def client_inventory(profile, scanner):
    selected = pack_options(child(profile, "options.txt").read_bytes()).get("resourcePacks", [])
    rows = []
    for pack, directory in ((False, "mods"), (True, "resourcepacks")):
        for path in sorted(child(profile, directory).iterdir()):
            plain(path)
            if pack and path.is_dir():
                rows.append(
                    {
                        "name": leaf(path.name),
                        "sha": None,
                        "pack": True,
                        "disabled": False,
                        "mods": [],
                        "error": "Unmanaged folder pack",
                        "enabled": "file/" + path.name in selected,
                    }
                )
                continue
            suffix = ".zip" if pack else ".jar"
            if not path.name.lower().removesuffix(".disabled").endswith(suffix):
                continue
            row = scanner.file(path, pack)
            row["enabled"] = "file/" + path.name in selected if pack else not row["disabled"]
            rows.append(row)
    return rows


def server_inventory(path, scanner):
    if path.is_dir():
        rows = [
            scanner.file(plain(p), fresh=True)
            for p in sorted(path.iterdir())
            if p.name.lower().removesuffix(".disabled").endswith(".jar")
        ]
    else:
        require(path.suffix.lower() == ".zip", "Select a mods folder or ZIP.")
        rows = []
        with zipfile.ZipFile(path) as archive:
            total = 0
            roots = set()
            for entry in archive.infolist():
                name = entry.filename
                if not name.lower().removesuffix(".disabled").endswith(".jar"):
                    continue
                parts = name.split("/")
                for part in parts:
                    leaf(part)
                require(len(parts) == 1 or parts[-2].lower() == "mods", "ZIP must contain a single mods folder.")
                roots.add(tuple(parts[:-1]))
                total += entry.file_size
                require(
                    len(roots) == 1
                    and total <= 8 * 1024**3
                    and entry.file_size <= 512 * 1024**2
                    and len(rows) < 5000,
                    "ZIP exceeds the single-inventory limits.",
                )
                rows.append(inspect_file(io.BytesIO(archive.read(entry)), parts[-1]))
    require(
        rows and len({r["name"].casefold() for r in rows}) == len(rows), "Empty or duplicate server inventory."
    )
    for r in rows:
        r["enabled"] = not r["disabled"]
    return rows


def launcher(profile):
    """Read only this exact instance in a WAL-aware snapshot, including store and lock state."""
    database = plain(profile.parent.parent / "app.db")
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        con.execute("BEGIN")
        row = con.execute(
            """
          SELECT i.id, i.install_stage, s.game_version, s.loader, s.loader_version, l.link_kind
          FROM instances i JOIN instance_content_sets s ON s.id=i.applied_content_set_id
          LEFT JOIN instance_links l ON l.instance_id=i.id WHERE i.path=?""",
            (profile.name,),
        ).fetchone()
        require(
            row and row["game_version"] == "26.2" and row["loader"] == "fabric",
            "Modrinth does not identify this instance as Minecraft 26.2 Fabric.",
        )
        files = con.execute(
            """
          SELECT f.relative_path, f.sha1, f.enabled, f.missing, st.materialization_kind,
                 EXISTS(SELECT 1 FROM instance_content_locks l WHERE l.file_id=f.id) AS locked
          FROM instance_files f LEFT JOIN store_instance_files st ON st.file_id=f.id
          WHERE f.instance_id=?""",
            (row["id"],),
        )
        return dict(row), {r["relative_path"].removesuffix(".disabled").casefold(): dict(r) for r in files}


def quiet_launcher(profile):
    import psutil

    for process in psutil.process_iter(["name"]):
        name = (process.info["name"] or "").casefold().removesuffix(".exe")
        if "modrinth" in name:
            raise ValueError("Close Modrinth App before changing the instance.")
        if name in ("java", "javaw"):
            try:
                args = " ".join(process.cmdline()).casefold()
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                raise ValueError("Cannot verify that Minecraft is closed.")
            require(
                not any(k in args for k in ("minecraft", "fabric-loader", "knotclient", "modrinth")),
                "Close Minecraft before changing the instance.",
            )
    info, files = launcher(profile)
    require(
        info["install_stage"] == "installed" and info["link_kind"] in ("unmanaged", None),
        "The launcher is installing or managing this instance remotely.",
    )
    return info, files
