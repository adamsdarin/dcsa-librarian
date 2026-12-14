"""Quarantine keeps a download only until the published library holds the same bytes.

Every library, document and decision here is synthetic.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from library_custodian import quarantine_retention as retention  # noqa: E402
from library_custodian.cli import build_parser  # noqa: E402

DAY = 86400


def write(path: Path, data: bytes | str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return path


def age(path: Path, seconds: float) -> None:
    moment = time.time() - seconds
    os.utime(path, (moment, moment))


def quarantined(folder: Path, name: str, data: bytes, days_old: float = 30, declared: str | None = None) -> Path:
    """A download with the .intake.json package the scans and doha-acquire write."""
    source = write(folder / name, data)
    package = write(folder / f"{name}.intake.json", json.dumps({
        "source_filename": name, "source_sha256": declared or hashlib.sha256(data).hexdigest(),
        "source_bytes": len(data), "retrieved_at": "2026-09-25T15:12:00Z",
        "approval_state": "quarantined_unreviewed"}))
    for path in (source, package):
        age(path, days_old * DAY)
    return source


class QuarantineRetentionTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.library = root / "library"
        self.quarantine = root / "quarantine"
        records, cases = [], []
        self.held = {}
        for document_id, relative, data, case in [
            ("policy-memo", "HUMAN_READABLE_DIRECTORY/POLICY/memo.pdf", b"%PDF memo bytes", None),
            ("doha-24-00001-h1", "HUMAN_READABLE_DIRECTORY/DOHA/24-00001.h1.pdf", b"%PDF decision one", "24-00001.h1"),
            ("doha-24-00002-h1", "HUMAN_READABLE_DIRECTORY/DOHA/24-00002.h1.pdf", b"%PDF decision two", None),
            ("other-size", "HUMAN_READABLE_DIRECTORY/POLICY/resized.pdf", b"%PDF resized", None),
        ]:
            human = write(self.library / relative, data)
            self.held[document_id] = human
            records.append({"document_id": document_id, "human_source_path": relative,
                            "source_sha256": hashlib.sha256(data).hexdigest(), "source_bytes": len(data)})
            if case:
                cases.append({"case_stem": f"{case}_ISCR", "decision_date": "2025-01-01"})
        # The library's copy of "other-size" was replaced after the manifest was written.
        write(self.held["other-size"], b"%PDF resized, longer now")
        write(self.library / retention.DOCUMENTS, "".join(json.dumps(r) + "\n" for r in records))
        write(self.library / retention.DOHA_CASES, "".join(json.dumps(c) + "\n" for c in cases))

        scan = self.quarantine / "20261001T140433Z"
        bulk = self.quarantine / "doha-acquire" / "20260925T151200Z" / "iscr-hearing-decisions"
        self.released = quarantined(scan / "dcsa-source", "memo.pdf", b"%PDF memo bytes")
        self.unreleased = quarantined(scan / "dcsa-source", "new-isl.pdf", b"%PDF not in the library")
        self.recent = quarantined(self.quarantine / "20261210T131911Z" / "src", "memo-copy.pdf", b"%PDF memo bytes",
                                  days_old=2)
        self.tampered = quarantined(scan / "dcsa-source", "tampered.pdf", b"%PDF changed after download",
                                    declared=hashlib.sha256(b"%PDF memo bytes").hexdigest())
        self.resized = quarantined(scan / "dcsa-source", "resized.pdf", b"%PDF resized")
        self.decision = quarantined(bulk, "24-00001.h1.pdf", b"%PDF decision one")
        # The library holds these bytes, but not under this case key: the Archivist's
        # doha-intake-plan would read the file, so it stays.
        self.other_case = quarantined(bulk, "24-00002.h1.pdf", b"%PDF decision two")
        self.exception = quarantined(bulk, "24-00009.h1.pdf", b"%PDF an exception under review")
        self.attempts = write(bulk.parent / "attempts.jsonl", '{"case_key": "24-00001.h1"}\n')
        self.refused = write(bulk.parent / "refused" / "24-00005.h1.html", b"<html>refused</html>")

    def removed(self, result) -> set[str]:
        return {Path(item["path"]).name for item in result["remove"]}

    def test_a_dry_run_lists_only_downloads_the_library_holds_and_changes_nothing(self) -> None:
        result = retention.prune(self.quarantine, self.library)
        self.assertTrue(result["dry_run"])
        self.assertEqual(self.removed(result), {"memo.pdf", "24-00001.h1.pdf"})
        kept = result["kept"]
        self.assertEqual(kept["the library does not hold these bytes"], 2)  # new-isl, the DOHA exception
        self.assertEqual(kept["released within the grace period"], 1)
        self.assertEqual(kept["the quarantined bytes differ from their package"], 1)
        self.assertEqual(kept["the library's file is missing or another size"], 1)
        self.assertEqual(kept["the library's DOHA manifest does not hold this case key"], 1)
        for path in (self.released, self.decision, self.unreleased, self.recent):
            self.assertTrue(path.is_file())
        self.assertEqual(result["totals"]["files"], 2)

    def test_applying_keeps_the_package_and_leaves_a_released_marker(self) -> None:
        result = retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertEqual(result["result"]["left"], [])
        for source in (self.released, self.decision):
            self.assertFalse(source.exists())
            package = source.with_name(source.name + ".intake.json")
            self.assertTrue(package.is_file(), "the source record must stay")
            marker = json.loads(source.with_name(source.name + retention.MARKER_SUFFIX).read_text(encoding="utf-8"))
            self.assertEqual(marker["source_sha256"], json.loads(package.read_text(encoding="utf-8"))["source_sha256"])
            self.assertTrue(marker["library_human_source_path"].startswith("HUMAN_READABLE_DIRECTORY/"))
            self.assertTrue(retention.released(source, marker["source_sha256"]))
        for path in (self.unreleased, self.recent, self.tampered, self.resized, self.other_case, self.exception,
                     self.attempts, self.refused):
            self.assertTrue(path.is_file(), f"{path.name} should have been kept")
        for human in self.held.values():
            self.assertTrue(human.is_file())
        # A second pass finds nothing more and counts what it already released.
        again = retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertEqual(again["remove"], [])
        self.assertEqual(again["kept"]["already released"], 2)

    def test_the_grace_period_can_be_shortened(self) -> None:
        result = retention.prune(self.quarantine, self.library, grace_days=1)
        self.assertIn("memo-copy.pdf", self.removed(result))
        with self.assertRaises(ValueError):
            retention.prune(self.quarantine, self.library, grace_days=-1)

    def test_a_marker_for_other_bytes_does_not_count_as_released(self) -> None:
        retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertFalse(retention.released(self.released, "0" * 64))
        self.assertFalse(retention.released(self.unreleased, hashlib.sha256(b"%PDF not in the library").hexdigest()))

    def link_to_the_library(self) -> None:
        self.released.unlink()
        os.link(self.held["policy-memo"], self.released)
        age(self.released, 30 * DAY)

    def test_a_download_hard_linked_to_the_library_is_unlinked_and_not_counted_as_freed(self) -> None:
        self.link_to_the_library()
        result = retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertFalse(self.released.exists())
        self.assertEqual(self.held["policy-memo"].read_bytes(), b"%PDF memo bytes")
        linked = [item for item in result["remove"] if item["path"] == str(self.released)]
        self.assertTrue(linked and linked[0]["linked"])
        self.assertLess(result["result"]["freed_bytes"], result["result"]["bytes"])

    def test_a_read_only_library_file_linked_into_quarantine_is_never_made_writable(self) -> None:
        self.link_to_the_library()
        os.chmod(self.held["policy-memo"], stat.S_IREAD)
        self.addCleanup(os.chmod, self.held["policy-memo"], stat.S_IWRITE | stat.S_IREAD)
        result = retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertEqual(self.held["policy-memo"].read_bytes(), b"%PDF memo bytes")
        self.assertFalse(os.stat(self.held["policy-memo"]).st_mode & stat.S_IWRITE,
                         "the library file's read-only attribute was cleared")
        marker = self.released.with_name(self.released.name + retention.MARKER_SUFFIX)
        if self.released.exists():  # Windows will not unlink a read-only file: it is left and named
            self.assertTrue(any(str(self.released) in line for line in result["result"]["left"]))
            self.assertFalse(marker.exists(), "a marker must not claim bytes that are still here")
        else:  # elsewhere a link goes whatever its mode
            self.assertTrue(marker.is_file())

    def test_a_quarantine_inside_the_library_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            retention.prune(self.library / "quarantine", self.library)
        with self.assertRaises(ValueError):
            retention.prune(self.library, self.library)

    def test_a_library_without_a_manifest_removes_nothing(self) -> None:
        (self.library / retention.DOCUMENTS).unlink()
        with self.assertRaises(ValueError):
            retention.prune(self.quarantine, self.library, apply_changes=True)
        self.assertTrue(self.released.is_file())

    def test_pruning_before_a_scan_reports_and_never_raises(self) -> None:
        summary = retention.before_scan(self.quarantine, self.library)
        self.assertEqual(summary["removed_files"], 2)
        self.assertEqual(summary["left"], [])
        self.assertFalse(self.released.exists())
        failed = retention.before_scan(self.quarantine, self.library / "missing")
        self.assertIn("error", failed)

    def test_the_command_is_a_dry_run_unless_applied(self) -> None:
        args = build_parser().parse_args(["quarantine-prune", "--library", str(self.library)])
        self.assertFalse(args.apply)
        self.assertEqual(args.grace_days, retention.DEFAULT_GRACE_DAYS)
        applied = build_parser().parse_args(["quarantine-prune", "--library", str(self.library), "--apply",
                                             "--grace-days", "3"])
        self.assertTrue(applied.apply)
        self.assertEqual(applied.grace_days, 3.0)


if __name__ == "__main__":
    unittest.main()
