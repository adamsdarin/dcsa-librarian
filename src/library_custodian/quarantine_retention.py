"""Quarantine holds a download only until the published library holds the same bytes.

A download waits in quarantine for the Archivist's gated release. Once the published
library holds exactly those bytes, the quarantined copy is a second copy of a
governed file, and it goes. What stays is the record: the .intake.json package
(source URL, redirect chain, retrieval time, MIME type, SHA-256), and beside it a
``<file>.released.json`` marker naming the library record that holds the bytes.

A download is removed only when all of these hold:

- it has a readable .intake.json package, and its bytes hash to the package's
  ``source_sha256``;
- a record of the published library manifest has that ``source_sha256``, and the
  record's human file exists with the same size;
- for a doha-acquire download, the library's DOHA manifest holds its case key, so
  the Archivist's doha-intake-plan counts it as held before reading its file;
- the package and the file are older than ``grace_days`` (default 7: Policy Watch
  looks back 7 days to finish an interrupted run, and a release rolled back in
  that time can still be redone from these bytes).

Anything else stays, whatever its age: an unreleased download is work waiting for
review. Nothing outside the quarantine directory is touched, the library is only
read, and a read-only file with another link is never made writable.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import stat
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DOCUMENTS = "ROBOT_READABLE_DIRECTORY/MANIFESTS/documents.jsonl"
DOHA_CASES = "ROBOT_READABLE_DIRECTORY/MANIFESTS/DOHA_CURRENT_PATHS.jsonl"
PACKAGE_SUFFIX = ".intake.json"
MARKER_SUFFIX = ".released.json"
DOHA_RUNS = "doha-acquire"
DEFAULT_GRACE_DAYS = 7.0
FAILURES = (OSError, ValueError, KeyError, json.JSONDecodeError)

ALREADY = "already released"
NO_FILE = "no file beside the package"
UNREADABLE = "the package is unreadable or names no source_sha256"
NOT_HELD = "the library does not hold these bytes"
NOT_HELD_CASE = "the library's DOHA manifest does not hold this case key"
RECENT = "released within the grace period"
DIFFERENT = "the quarantined bytes differ from their package"
LIBRARY_FILE = "the library's file is missing or another size"
LINK = "a symbolic link or junction, not a download"


def _utc(moment: float) -> str:
    return datetime.fromtimestamp(moment, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    attributes = getattr(os.stat(path, follow_symlinks=False), "st_file_attributes", 0)
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _guard(quarantine_dir: Path, library_root: Path) -> None:
    if _inside(quarantine_dir, library_root):
        raise ValueError(f"the quarantine directory {quarantine_dir} is inside the library {library_root}; refusing")


def library_holdings(library_root: Path) -> tuple[dict[str, dict[str, Any]], set[str]]:
    """The library's records by source SHA-256, and the DOHA case keys it holds."""
    manifest = library_root / DOCUMENTS
    if not manifest.is_file():
        raise ValueError(f"no published library manifest at {manifest}, so nothing can be shown to be held")
    by_hash: dict[str, dict[str, Any]] = {}
    with open(manifest, encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                record = json.loads(line)
                digest = record.get("source_sha256") or record.get("sha256")
                if digest:
                    by_hash.setdefault(digest, record)
    cases: set[str] = set()
    doha = library_root / DOHA_CASES
    if doha.is_file():
        with open(doha, encoding="utf-8-sig") as handle:
            for line in handle:
                if line.strip():
                    # The key the Archivist's doha-intake-plan uses (doha_bulk.held_cases).
                    cases.add(str(json.loads(line).get("case_stem", "")).split("_")[0].lower())
    return by_hash, cases


def marker_for(source: Path) -> Path:
    return source.with_name(source.name + MARKER_SUFFIX)


def released(source: Path, source_sha256: str | None) -> bool:
    """Whether these bytes left quarantine because the library holds them."""
    try:
        marker = json.loads(marker_for(source).read_text(encoding="utf-8"))
    except FAILURES:
        return False
    return bool(source_sha256) and isinstance(marker, dict) and marker.get("source_sha256") == source_sha256


def plan(quarantine_dir: Path, library_root: Path, grace_days: float = DEFAULT_GRACE_DAYS,
         now: float | None = None) -> dict[str, Any]:
    """What pruning would remove and why the rest stays. Reads only."""
    if isinstance(grace_days, bool) or not isinstance(grace_days, (int, float)) or grace_days < 0:
        raise ValueError("grace_days must be a number of days, 0 or more")
    _guard(quarantine_dir, library_root)
    by_hash, cases = library_holdings(library_root)
    moment = time.time() if now is None else now
    grace = float(grace_days) * 86400
    kept: collections.Counter[str] = collections.Counter()
    remove: list[dict[str, Any]] = []
    packages = sorted(quarantine_dir.rglob(f"*{PACKAGE_SUFFIX}")) if quarantine_dir.is_dir() else []
    for package_path in packages:
        source = package_path.with_name(package_path.name[: -len(PACKAGE_SUFFIX)])
        if not source.exists() and not source.is_symlink():
            kept[ALREADY if marker_for(source).is_file() else NO_FILE] += 1
            continue
        if _is_link(source) or not source.is_file():
            kept[LINK] += 1
            continue
        try:
            package = json.loads(package_path.read_text(encoding="utf-8"))
            declared = package.get("source_sha256") if isinstance(package, dict) else None
        except FAILURES:
            declared = None
        if not declared:
            kept[UNREADABLE] += 1
            continue
        record = by_hash.get(declared)
        if record is None:  # cheap, and true of everything waiting for review: no file is read
            kept[NOT_HELD] += 1
            continue
        if DOHA_RUNS in package_path.relative_to(quarantine_dir).parts[:1]:
            if Path(str(package.get("source_filename", source.name))).stem.lower() not in cases:
                kept[NOT_HELD_CASE] += 1
                continue
        status = os.stat(source)
        if moment - max(status.st_mtime, package_path.stat().st_mtime) < grace:
            kept[RECENT] += 1
            continue
        if _sha256(source) != declared:
            kept[DIFFERENT] += 1
            continue
        human = library_root / str(record.get("human_source_path") or "")
        if not record.get("human_source_path") or not human.is_file() or human.stat().st_size != status.st_size:
            kept[LIBRARY_FILE] += 1
            continue
        remove.append({"path": str(source), "package": str(package_path), "source_sha256": declared,
                       "bytes": status.st_size, "linked": status.st_nlink > 1,
                       "library_document_id": record.get("document_id"),
                       "library_human_source_path": record.get("human_source_path")})
    files = len(remove)
    size = sum(item["bytes"] for item in remove)
    freed = sum(item["bytes"] for item in remove if not item["linked"])
    return {"schema_version": "1.0", "quarantine_dir": str(quarantine_dir), "library_root": str(library_root),
            "planned_utc": _utc(moment), "grace_days": float(grace_days), "packages": len(packages),
            "remove": remove, "kept": dict(kept), "totals": {"files": files, "bytes": size, "freed_bytes": freed}}


def _remove(item: dict[str, Any], quarantine_dir: Path, library_root: Path, moment: float,
            result: dict[str, Any]) -> None:
    source = Path(item["path"])
    if not _inside(source, quarantine_dir) or _inside(source, library_root):
        result["left"].append(f"{source} (outside the quarantine directory; refused)")
        return
    marker = marker_for(source)
    marker.write_text(json.dumps({
        "schema_version": "1.0", "released_utc": _utc(moment), "source_filename": source.name,
        "source_sha256": item["source_sha256"], "source_bytes": item["bytes"],
        "library_document_id": item["library_document_id"],
        "library_human_source_path": item["library_human_source_path"],
        "note": "The published library holds these exact bytes, so the quarantined copy was removed "
                "(quarantine-prune). The .intake.json beside this marker keeps the source record.",
    }, indent=2) + "\n", encoding="utf-8")
    try:
        try:
            os.unlink(source)
        except PermissionError:
            if item["linked"]:
                # Read-only and linked elsewhere: clearing the attribute would change the
                # other link's file too, possibly the library's own. Leave it and say so.
                raise
            os.chmod(source, os.stat(source).st_mode | stat.S_IWRITE)
            os.unlink(source)
    except OSError as error:
        marker.unlink(missing_ok=True)  # the marker says the bytes are gone; they are not
        reason = "read-only with another link; not made writable" if item["linked"] else (error.strerror or error)
        result["left"].append(f"{source} ({reason})")
        return
    result["files"] += 1
    result["bytes"] += item["bytes"]
    if not item["linked"]:
        result["freed_bytes"] += item["bytes"]


def apply(found: dict[str, Any], now: float | None = None) -> dict[str, Any]:
    """Remove what ``plan`` listed, each with its released marker."""
    quarantine_dir, library_root = Path(found["quarantine_dir"]), Path(found["library_root"])
    _guard(quarantine_dir, library_root)
    moment = time.time() if now is None else now
    result: dict[str, Any] = {"files": 0, "bytes": 0, "freed_bytes": 0, "left": []}
    for item in found["remove"]:
        _remove(item, quarantine_dir, library_root, moment, result)
    return result


def prune(quarantine_dir: Path, library_root: Path, apply_changes: bool = False,
          grace_days: float = DEFAULT_GRACE_DAYS, now: float | None = None) -> dict[str, Any]:
    found = plan(quarantine_dir, library_root, grace_days, now)
    found["dry_run"] = not apply_changes
    if apply_changes:
        found["result"] = apply(found, now)
    return found


def summary(found: dict[str, Any]) -> dict[str, Any]:
    """The prune's outcome without its file list, for a scan report."""
    result = found.get("result") or {}
    return {"dry_run": found["dry_run"], "grace_days": found["grace_days"], "packages": found["packages"],
            "removed_files": result.get("files", 0), "removed_bytes": result.get("bytes", 0),
            "freed_bytes": result.get("freed_bytes", 0), "left": result.get("left", []), "kept": found["kept"]}


def before_scan(quarantine_dir: Path, library_root: Path, grace_days: float = DEFAULT_GRACE_DAYS) -> dict[str, Any]:
    """Prune ahead of a downloading scan. Never raises: a failure is reported, the scan goes on."""
    try:
        return summary(prune(quarantine_dir, library_root, apply_changes=True, grace_days=grace_days))
    except Exception as error:  # any failure at all: a prune must never stop a scan
        return {"error": f"{type(error).__name__}: {error}"}
