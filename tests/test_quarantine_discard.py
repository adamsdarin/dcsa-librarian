from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from library_custodian.quarantine_discard import discard_quarantined

URL = "https://www.odni.gov/download/13202/"
BODY = b"%PDF a held copy"


class QuarantineDiscardTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name)
        self.quarantine = self.root / "quarantine"
        self.record = self.root / "config" / "quarantine_discards.json"

    def _hold(self, run: str, body: bytes = BODY, sha256: str | None = None) -> Path:
        folder = self.quarantine / run / "odni-icd-policies"
        folder.mkdir(parents=True)
        file = folder / "ICD-124.pdf"
        file.write_bytes(body)
        (folder / "ICD-124.pdf.intake.json").write_text(json.dumps({
            "requested_source_uri": URL, "source_id": "odni-icd-policies",
            "source_sha256": sha256 or hashlib.sha256(body).hexdigest(),
        }), encoding="utf-8")
        return file

    def test_a_held_copy_is_removed_and_the_decision_recorded(self) -> None:
        first, second = self._hold("20261203T123349Z"), self._hold("20261203T155635Z")
        for file in (first, second):
            result = discard_quarantined(self.quarantine, file, "Duplicate baseline copy; owner chose removal.", "owner",
                                         self.record, today=date(2026, 12, 13))
            self.assertEqual(result["status"], "discarded")
            self.assertFalse(file.exists())
            self.assertFalse(file.with_name(file.name + ".intake.json").exists())
        discards = json.loads(self.record.read_text(encoding="utf-8"))["discards"]
        self.assertEqual([entry["file"] for entry in discards],
                         ["20261203T123349Z/odni-icd-policies/ICD-124.pdf", "20261203T155635Z/odni-icd-policies/ICD-124.pdf"])
        self.assertEqual(discards[0]["source_url"], URL)
        self.assertEqual(discards[0]["decided_at"], "2026-12-13")
        self.assertEqual(discards[0]["source_sha256"], hashlib.sha256(BODY).hexdigest())

    def test_refusals_change_nothing(self) -> None:
        held = self._hold("20261203T123349Z")
        outside = self.root / "elsewhere.pdf"
        outside.write_bytes(BODY)
        altered = self._hold("20261207T103022Z", sha256="0" * 64)
        unpackaged = self.quarantine / "20261210T000000Z" / "lonely.pdf"
        unpackaged.parent.mkdir(parents=True)
        unpackaged.write_bytes(BODY)
        cases = [
            (held, "short", "owner"),
            (held, "A reason long enough to check.", " "),
            (outside, "A reason long enough to check.", "owner"),
            (altered, "A reason long enough to check.", "owner"),
            (unpackaged, "A reason long enough to check.", "owner"),
        ]
        for file, reason, decided_by in cases:
            with self.assertRaises(ValueError):
                discard_quarantined(self.quarantine, file, reason, decided_by, self.record)
        for file in (held, outside, altered, unpackaged):
            self.assertTrue(file.is_file())
        self.assertFalse(self.record.exists())


if __name__ == "__main__":
    unittest.main()
