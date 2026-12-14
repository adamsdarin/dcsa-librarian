from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from library_custodian.quarantine_compare import compare_with_held

HELD_TEXT = "INDUSTRIAL SECURITY LETTER\nISL 2026-01\nContractors must train program personnel.\n\fSee https://old.example/doc for the package."


class QuarantineCompareTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        root = Path(self._temp.name).resolve()
        self.library = root / "library"
        manifests = self.library / "ROBOT_READABLE_DIRECTORY" / "MANIFESTS"
        manifests.mkdir(parents=True)
        human = self.library / "HUMAN" / "ISL 2026-01.pdf"
        human.parent.mkdir(parents=True)
        human.write_bytes(b"held bytes")
        (manifests / "documents.jsonl").write_text(
            json.dumps({"document_id": "isl-2026-01-other", "human_source_path": "HUMAN/other.pdf"}) + "\n"
            + json.dumps({"document_id": "isl-2026-01", "title": "ISL 2026-01", "human_source_path": "HUMAN/ISL 2026-01.pdf"}) + "\n",
            encoding="utf-8")
        self.held = human
        self.copy = root / "quarantine" / "ISL_rev.pdf"
        self.copy.parent.mkdir()
        self.copy.write_bytes(b"other bytes")
        self.texts = {self.held: HELD_TEXT}

    def _compare(self, text: str) -> dict:
        self.texts[self.copy] = text
        return compare_with_held(self.copy, self.library, "isl-2026-01", lambda path: self.texts[path.resolve()])

    def test_the_same_bytes_need_no_reading(self) -> None:
        self.copy.write_bytes(b"held bytes")
        result = compare_with_held(self.copy, self.library, "isl-2026-01", lambda path: self.fail("not read"))
        self.assertEqual(result["verdict"], "same_bytes")

    def test_page_breaks_and_spacing_are_not_differences(self) -> None:
        result = self._compare("I NDUSTRIAL SECURITY LETTER ISL 2026-01 Contractors must train\n\fprogram personnel. "
                               "See https://old.example/doc for the package.")
        self.assertEqual((result["verdict"], result["differences"]), ("same_text", []))

    def test_a_changed_link_is_listed_for_the_reader(self) -> None:
        result = self._compare(HELD_TEXT.replace("old.example/doc", "new.example/file"))
        self.assertEqual(result["verdict"], "differs")
        self.assertEqual(result["differences"], [{"held": "old", "quarantined": "new"}, {"held": "doc", "quarantined": "file"}])

    def test_changed_wording_is_listed(self) -> None:
        result = self._compare(HELD_TEXT.replace("must train", "may train"))
        self.assertEqual(result["verdict"], "differs")
        self.assertEqual(result["differences"], [{"held": "must", "quarantined": "may"}])
        self.assertEqual(result["words_in_differing_passages"], 1)

    def test_what_cannot_be_compared_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            compare_with_held(self.copy, self.library, "not-held", lambda path: HELD_TEXT)
        with self.assertRaises(ValueError):
            self._compare("")  # a scan: no text to compare


if __name__ == "__main__":
    unittest.main()
