"""Record a decision to keep a document out of the corpus.

Added 2026-11-18 for Policy Watch (fsotools-website docs/policy-watch/REQUIREMENTS.md
R9): a GAO or Inspector General report, an OPM memo or a Federal Register notice
that a reviewer reads and finds off-topic is discarded, and the discard is a
recorded decision, never a silent deletion. The entry goes into
config/catalog_exclusions.json, which `discover` already honours: the document is
still counted and reported under `excluded` on every later scan, but it is never
offered for review or downloaded again. Removing the entry undoes the decision.

When the reviewed copy is still in quarantine, it is removed in the same step,
and only after its intake package proves it is the document being excluded.
Nothing here touches the library.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .discovery import canonicalize_url


MIN_REASON = 12


def record_exclusion(
    exclusions_path: Path,
    url: str,
    reason: str,
    decided_by: str,
    *,
    title: str | None = None,
    source_id: str | None = None,
    quarantined: Path | None = None,
    quarantine_dir: Path | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Add one exclusion and, optionally, remove its quarantined copy.

    Refuses, and changes nothing, when the reason is too short to be a reason,
    when the quarantined file is outside the quarantine directory, or when its
    intake package names a different document.
    """
    canonical = canonicalize_url(url)
    reason = " ".join((reason or "").split())
    if len(reason) < MIN_REASON:
        raise ValueError(f"an exclusion needs a reason a later reader can check (at least {MIN_REASON} characters)")
    if not (decided_by or "").strip():
        raise ValueError("an exclusion needs decided_by")

    remove: list[Path] = []
    if quarantined is not None:
        if quarantine_dir is None:
            raise ValueError("quarantine_dir is required to remove a quarantined copy")
        file = quarantined.resolve()
        root = quarantine_dir.resolve()
        if root not in file.parents:
            raise ValueError(f"{file} is not inside the quarantine directory {root}; nothing outside quarantine is ever removed")
        package_path = file.with_name(file.name + ".intake.json")
        if not file.is_file() or not package_path.is_file():
            raise ValueError(f"{file} and its .intake.json must both exist in quarantine")
        package = json.loads(package_path.read_text(encoding="utf-8-sig"))
        named = {canonicalize_url(package[field]) for field in ("requested_source_uri", "resolved_source_uri") if package.get(field)}
        if canonical not in named:
            raise ValueError(f"{package_path.name} is for {sorted(named)}, not {canonical}; nothing was changed")
        remove = [file, package_path]

    data = json.loads(exclusions_path.read_text(encoding="utf-8-sig")) if exclusions_path.is_file() else {"schema_version": "1.0", "exclusions": []}
    entries = data.setdefault("exclusions", [])
    existing = next((entry for entry in entries if canonicalize_url(str(entry.get("url", ""))) == canonical), None)
    status = "already_excluded" if existing else "excluded"
    if existing is None:
        entry: dict[str, Any] = {"url": canonical, "reason": reason, "decided_at": (today or date.today()).isoformat(), "decided_by": decided_by.strip()}
        if title:
            entry["title"] = " ".join(title.split())
        if source_id:
            entry["source_id"] = source_id
        entries.append(entry)
        exclusions_path.parent.mkdir(parents=True, exist_ok=True)
        exclusions_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for path in remove:
        path.unlink()
    return {"status": status, "url": canonical, "exclusions_file": str(exclusions_path), "removed_from_quarantine": [str(path) for path in remove]}
