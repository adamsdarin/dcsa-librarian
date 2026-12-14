"""Remove a quarantined download without excluding its document.

`exclude` keeps a document out of the corpus for good: its address is never
probed or downloaded again. That is wrong for a download that is only surplus,
such as a second copy of a file the scan fetched twice, or a baseline document
the owner chose not to back-fill: the document stays watched, and a later change
to it must still be found. This removes such a copy and records the decision in
config/quarantine_discards.json (owner, 2026-12-13: "Remove the duplicates").

A copy is removed only when it is inside the quarantine directory, it has its
.intake.json package beside it, and its bytes hash to the package's
``source_sha256``. Nothing here touches the library or the exclusions.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

MIN_REASON = 12


def discard_quarantined(
    quarantine_dir: Path,
    quarantined: Path,
    reason: str,
    decided_by: str,
    record_path: Path,
    *,
    today: date | None = None,
) -> dict[str, Any]:
    """Remove one quarantined download and its package, and record why.

    Refuses, and changes nothing, when the reason is too short to be a reason,
    when the file is outside the quarantine directory, when its package is
    missing, or when its bytes are not the ones the package describes.
    """
    reason = " ".join((reason or "").split())
    if len(reason) < MIN_REASON:
        raise ValueError(f"a discard needs a reason a later reader can check (at least {MIN_REASON} characters)")
    if not (decided_by or "").strip():
        raise ValueError("a discard needs decided_by")
    file = quarantined.resolve()
    root = quarantine_dir.resolve()
    if root not in file.parents:
        raise ValueError(f"{file} is not inside the quarantine directory {root}; nothing outside quarantine is ever removed")
    package_path = file.with_name(file.name + ".intake.json")
    if not file.is_file() or not package_path.is_file():
        raise ValueError(f"{file} and its .intake.json must both exist in quarantine")
    package = json.loads(package_path.read_text(encoding="utf-8-sig"))
    expected = str(package.get("source_sha256") or "")
    actual = hashlib.sha256(file.read_bytes()).hexdigest()
    if not expected or actual != expected:
        raise ValueError(f"{file.name} does not hash to its package's source_sha256; nothing was changed")

    data = json.loads(record_path.read_text(encoding="utf-8-sig")) if record_path.is_file() else {"schema_version": "1.0", "discards": []}
    entry: dict[str, Any] = {
        "file": file.relative_to(root).as_posix(),
        "source_url": package.get("requested_source_uri") or package.get("resolved_source_uri"),
        "source_sha256": expected,
        "reason": reason,
        "decided_by": decided_by.strip(),
        "decided_at": (today or date.today()).isoformat(),
    }
    if package.get("source_id"):
        entry["source_id"] = package["source_id"]
    data.setdefault("discards", []).append(entry)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for path in (file, package_path):
        path.unlink()
    return {"status": "discarded", "record": str(record_path), "removed_from_quarantine": [str(file), str(package_path)], **entry}
