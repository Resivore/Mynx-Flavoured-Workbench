"""Private storage and filesystem boundaries shared by the deployment engine."""

from __future__ import annotations

import hashlib
import json
import ntpath
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath

from tools.artifact_retention import _assert_plain_components


class Refused(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Refused(message)


def now():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def leaf(name):
    require(
        isinstance(name, str)
        and 0 < len(name) <= 255
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        and not name.endswith((" ", "."))
        and not _reserved(name),
        "Unsafe filename.",
    )
    return name


def _reserved(name):
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


def plain(path):
    path = Path(path)
    require(
        path.is_absolute() and ".." not in path.parts and not str(path).startswith("\\\\"),
        "A local absolute path is required.",
    )
    _assert_plain_components(Path(path.anchor), path, "deployment", allow_missing=True)
    return path


def child(root, *parts):
    return plain(Path(root).joinpath(*(leaf(p) for p in parts)))


def digest(path):
    with plain(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path, default=None):
    return json.loads(plain(path).read_text("utf-8-sig")) if path.exists() else default


def save(path, data):
    atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def atomic(path, data):
    plain(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, plain(path))
    finally:
        Path(tmp).unlink(missing_ok=True)


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def target(config):
    profiles = plain(Path(os.environ["APPDATA"]) / "ModrinthApp" / "profiles")
    # Authorizations are installed locally by the owner, never accepted from the UI.
    path = Path(config["instance"])
    require(
        path.parent == profiles
        and path.name.casefold() not in {"matcha flavoured 26.1.2", "matcha flavoured 26.2 workbench"}
        and "workbench" not in path.name.casefold()
        and "26.1.2" not in path.name,
        "Select an explicitly authorized 26.2 gameplay instance.",
    )
    require(child(profiles, path.name).is_dir(), "Authorized gameplay instance is unavailable.")
    require(path.resolve() == path, "Configure the full canonical gameplay path.")
    return path


def import_path(path, config):
    path = Path(path)
    profiles = Path(os.environ["APPDATA"]) / "ModrinthApp" / "profiles"
    require(
        not path.is_relative_to(profiles)
        and not profiles.is_relative_to(path)
        and not any(p.casefold() == "originals" for p in path.parts),
        "Select a separate local server inventory copy.",
    )
    resolved = plain(path).resolve(strict=True)
    require(
        not resolved.is_relative_to(profiles.resolve())
        and not profiles.resolve().is_relative_to(resolved)
        and all(p.casefold() != "originals" for p in resolved.parts),
        "Select a separate server inventory copy.",
    )
    return resolved
