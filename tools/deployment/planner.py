"""Match by canonical bytes; use names and mod IDs only to detect uncertainty."""

import re
from collections import defaultdict

from .catalog import CLIENT_FUNCTION, PAIRS
from .common import child, require


def sha(release):
    return ((release or {}).get("artifact") or {}).get("sha256")


def label(release):
    if not release:
        return "—"
    c = release.get("canary")
    version = release["version"]
    return (f"C{c} · " if c and not re.match(rf"^C{c}(?:\b|$)", version) else "") + version


def metadata(catalog, scanner):
    ids, names, current = defaultdict(set), defaultdict(set), {}
    for uid, manifest in catalog.projects.items():
        for r in catalog.history.get(uid, {}).values():
            names[r["artifact"]["filename"].casefold()].add(uid)
        r = manifest["state"]["releases"]["current"]
        if not sha(r):
            continue
        path = child(catalog.repo, *catalog.paths[uid].parts, "artifacts", r["artifact"]["filename"])
        if path.is_file():
            row = scanner.file(path, catalog.paths[uid].parts[0] == "resourcepacks")
            if row["sha"] == sha(r) and not row["error"]:
                current[uid] = row
                if row["mods"]:
                    ids[row["mods"][0]["id"]].add(uid)
    return ids, names, current


def identify(catalog, rows, index):
    ids, names, _ = index
    # Historical ID aliases may be learned from any exact, renamed installed file.
    ids = {k: set(v) for k, v in ids.items()}
    for r in rows:
        exact = catalog.by_hash.get(r["sha"], [])
        if len(exact) == 1 and r["mods"]:
            ids.setdefault(r["mods"][0]["id"], set()).update(exact)
    for r in rows:
        exact = catalog.by_hash.get(r["sha"], [])
        candidates = set(exact or names.get(r["name"].casefold().removesuffix(".disabled"), ()))
        if not exact and r["mods"]:
            candidates.update(ids.get(r["mods"][0]["id"], ()))
        if not exact and r["pack"]:
            stem = re.sub(r"[^a-z0-9]+", " ", r["name"].casefold()).strip()
            for uid, path in catalog.paths.items():
                slug = path.name.replace("-", " ")
                if path.parts[0] == "resourcepacks" and (stem == slug or stem.startswith(slug + " ")):
                    candidates.add(uid)
        r["matches"] = sorted(candidates)
        r["uid"] = exact[0] if len(exact) == 1 else None
        r["kind"] = (
            "Workbench"
            if r["uid"]
            else "Unresolved"
            if candidates or r["error"] and r["error"] != "Unmanaged folder pack"
            else "Third party"
        )
    return rows


def choose(rows):
    active = [r for r in rows if r["enabled"]]
    choices = active or rows
    if len(choices) > 1:
        return None, "Multiple active or indistinguishable installed versions."
    if choices and not choices[0]["uid"]:
        return None, "Installed identity lacks an exact canonical hash."
    return (choices[0] if choices else None), ""


def server_side(catalog, uid, meta):
    if catalog.paths[uid].parts[0] == "resourcepacks":
        return False
    if catalog.projects[uid]["identity"]["project_id"] in CLIENT_FUNCTION:
        return False
    return bool(meta and meta["mods"] and meta["mods"][0].get("environment") != "client")


def version_tuple(value):
    match = re.fullmatch(r"(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.-]*))?(?:\+.*)?", value)
    if not match:
        return None
    nums = list(map(int, match[1].split(".")))
    while nums and nums[-1] == 0:
        nums.pop()
    pre = tuple((0, int(x)) if x.isdigit() else (1, x) for x in (match[2] or "").split("."))
    return tuple(nums), match[2] is None, pre if match[2] else ()


def satisfies(version, specs):
    if isinstance(specs, list):
        return any(satisfies(version, item) for item in specs)
    for term in specs.split():
        if term in ("*", "x", "X"):
            continue
        m = re.fullmatch(r"(>=|<=|>|<|=|~|\^)?(.+)", term)
        op, val = m[1] or "=", m[2]
        if re.search(r"(?:^|\.)(?:x|X|\*)$", val):
            prefix = val.rsplit(".", 1)[0]
            if not (version == prefix or version.startswith(prefix + ".")):
                return False
            continue
        a, b = version_tuple(version), version_tuple(val)
        if a is None or b is None:
            if op != "=" or version != val:
                return False
        elif op in ("~", "^"):
            count = 2 if op == "~" else 1
            prefix = val.split("+")[0].split("-")[0].split(".")[:count]
            if a < b or version.split(".")[: len(prefix)] != prefix:
                return False
        elif not {"=": a == b, ">=": a >= b, ">": a > b, "<=": a <= b, "<": a < b}[op]:
            return False
    return True


def conflicts(rows, platform, side="client", partial=False, known_ids=()):
    providers = defaultdict(set)
    top = defaultdict(list)
    mods = []
    for row in rows:
        if row["pack"] or not row["enabled"]:
            continue
        for i, m in enumerate(row["mods"]):
            if m.get("environment", "*") not in ("*", side):
                continue
            mods.append(m)
            if i == 0:
                for key in {m["id"], *m.get("provides", [])}:
                    top[key].append(row["name"])
            for key in [m["id"], *m.get("provides", [])]:
                providers[key].add(m["version"])
    for k, v in platform.items():
        providers[k].add(v)
    problems = set()
    for k, files in top.items():
        if len(files) > 1:
            problems.add((k, "Duplicate enabled mod ID " + k))
    for m in mods:
        for kind in ("depends", "breaks"):
            for key, spec in m.get(kind, {}).items():
                if key in platform and platform[key] is None:
                    continue
                if partial and key not in providers and key not in known_ids:
                    continue
                ok = any(satisfies(v, spec) for v in providers[key])
                if (kind == "depends" and not ok) or (kind == "breaks" and ok):
                    problems.add((m["id"], f"{m['id']} {kind} {key} {spec}"))
    return problems


def check_transition(before, after, touched, platform, side="client", *, partial=False, known_ids=()):
    previous = conflicts(before, platform, side, partial, known_ids)
    following = conflicts(after, platform, side, partial, known_ids)
    errors = [
        text
        for mid, text in following
        if (mid, text) not in previous or mid in touched or text.startswith("Duplicate enabled mod ID")
    ]
    require(not errors, "Resolve dependency conflicts: " + " · ".join(sorted(errors)))


def check_pairs(catalog, desired, changed):
    by_slug = {m["identity"]["project_id"]: u for u, m in catalog.projects.items()}
    for pair in PAIRS:
        if not all(slug in by_slug for slug, _ in pair):
            continue
        keys = [by_slug[s] for s, _ in pair]
        if set(keys).intersection(changed):
            flags = [(desired.get(u) or {}).get("canary", 0) >= floor for u, (_, floor) in zip(keys, pair)]
            require(
                len(set(flags)) == 1,
                "Select the coordinated Matcha Flavoured Data and Mynx Ribbits releases together.",
            )
