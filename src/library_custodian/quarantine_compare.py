"""Compare a quarantined download with a document the library already holds.

DCSA sometimes serves another copy of a document the library holds: the same
letter under a new address, saved again with a repaired link or a different
stamp. Its bytes differ, so the scan reports it, and an intake would add a
second copy. The owner's rule (2026-12-13, ISL 2026-01): "compare the documents
and if they're the same, ignore."

This reads both files with the same extractor and reports every passage where
their words differ, ignoring page breaks, line breaks and spacing inside words.
It decides only the two clear cases: ``same_bytes`` and ``same_text``. Anything
else is ``differs``, with the passages listed, for a reader to judge whether the
wording changed or only a link, a stamp or the layout did. Nothing is written;
the library is only read. A copy judged the same is removed with
``quarantine-discard``, which records why.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from typing import Any, Callable

DOCUMENTS = "ROBOT_READABLE_DIRECTORY/MANIFESTS/documents.jsonl"
MAX_LISTED = 40
MAX_PASSAGE = 300


def pdftotext(binary: str | None = None) -> Callable[[Path], str]:
    """The text of a PDF as pdftotext reads it, in reading order."""
    program = binary or shutil.which("pdftotext")

    def extract(path: Path) -> str:
        if not program:
            raise ValueError("pdftotext is not on PATH; pass --pdftotext")
        done = subprocess.run([program, "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=300)
        if done.returncode != 0:
            raise ValueError(f"pdftotext failed on {path.name}: {done.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return done.stdout.decode("utf-8", "replace")

    return extract


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).casefold())


def _held_record(library_root: Path, document_id: str) -> dict[str, Any]:
    manifest = library_root / DOCUMENTS
    if not manifest.is_file():
        raise ValueError(f"no library manifest at {manifest}")
    with manifest.open(encoding="utf-8") as lines:
        for line in lines:
            if document_id in line:
                record = json.loads(line)
                if record.get("document_id") == document_id:
                    return record
    raise ValueError(f"the library holds no document {document_id!r}")


def compare_with_held(
    quarantined: Path,
    library_root: Path,
    document_id: str,
    extract: Callable[[Path], str] | None = None,
) -> dict[str, Any]:
    """Report how a quarantined file differs from the library's copy of ``document_id``."""
    quarantined = quarantined.resolve()
    if not quarantined.is_file():
        raise ValueError(f"{quarantined} is not a file")
    record = _held_record(library_root.resolve(), document_id)
    held = library_root.resolve() / str(record.get("human_source_path") or "")
    if not held.is_file():
        raise ValueError(f"the library's file for {document_id} is missing: {held}")
    result: dict[str, Any] = {
        "quarantined": str(quarantined),
        "held_document_id": document_id,
        "held_title": record.get("title"),
        "held_file": str(held),
    }
    if hashlib.sha256(quarantined.read_bytes()).hexdigest() == hashlib.sha256(held.read_bytes()).hexdigest():
        return {**result, "verdict": "same_bytes", "difference_count": 0, "differences": []}

    extract = extract or pdftotext()
    ours, theirs = _words(extract(quarantined)), _words(extract(held))
    if not ours or not theirs:
        raise ValueError("one of the two files has no extractable text (a scan?); they cannot be compared this way")
    differences: list[dict[str, str]] = []
    changed_words = 0
    matcher = difflib.SequenceMatcher(None, theirs, ours, autojunk=False)
    for tag, held_from, held_to, new_from, new_to in matcher.get_opcodes():
        if tag == "equal":
            continue
        before, after = theirs[held_from:held_to], ours[new_from:new_to]
        if "".join(before) == "".join(after):
            continue  # the same characters, spaced differently by the extraction
        changed_words += max(len(before), len(after))
        differences.append({"held": " ".join(before)[:MAX_PASSAGE], "quarantined": " ".join(after)[:MAX_PASSAGE]})
    return {
        **result,
        "verdict": "differs" if differences else "same_text",
        "held_words": len(theirs),
        "quarantined_words": len(ours),
        "words_in_differing_passages": changed_words,
        "difference_count": len(differences),
        "differences": differences[:MAX_LISTED],
        "note": "same_text and same_bytes are decided here. For 'differs', read the passages: a copy whose wording is "
                "unchanged (only a link, a stamp, a marking or the layout differs) is the same document; a changed "
                "sentence, number or date is a revision.",
    }
