from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from library_custodian.discovery import (
    ENRICHED_MANIFEST,
    canonicalize_url,
    discover,
    load_known_documents,
    load_unsourced_documents,
)

from test_intake import HANDBOOK, PDF, StubFetcher, fixture


def hold_without_url(library: Path, data: bytes) -> None:
    """The library already has the handbook's bytes but no official URL on record."""
    human = library / "HUMAN/DCSA FCL_Orientation_Handbook_20260828.pdf"
    human.parent.mkdir(parents=True)
    human.write_bytes(data)
    record = {"document_id": "fcl-handbook", "human_source_path": "HUMAN/DCSA FCL_Orientation_Handbook_20260828.pdf"}
    (library / "documents.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")


def record_in_enriched(library: Path, document_id: str, url: str) -> None:
    """The Archivist recorded an official URL by decision: in the enriched manifest only."""
    enriched = library / ENRICHED_MANIFEST
    enriched.parent.mkdir(parents=True)
    record = {"document_id": document_id, "source_url": url, "source_url_basis": "reacquired_bytes_identical"}
    enriched.write_text(json.dumps(record) + "\n", encoding="utf-8")


class ProvenanceTests(unittest.TestCase):
    def scan(self, retained: bytes) -> tuple[dict, Path]:
        root = Path(self._dir.name)
        library, registry, exclusions = fixture(root, with_exclusion=True)
        hold_without_url(library, retained)
        with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
            report = discover(library, registry, root / "state", root / "q", download=True, exclusions_path=exclusions)
        return report, root

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_identical_bytes_record_the_official_url(self) -> None:
        report, root = self.scan(PDF)
        self.assertEqual(report["counts"]["provenance_verified"], 1)
        row = report["provenance"][0]
        self.assertEqual((row["document_id"], row["status"], row["requested_url"]), ("fcl-handbook", "verified", HANDBOOK))
        ledger = (root / "state/provenance/provenance.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(ledger[0])["run_id"], report["run_id"])
        # nothing is quarantined: the library already holds these exact bytes
        self.assertEqual(report["counts"]["downloaded_to_quarantine"], 0)

    def test_a_matching_name_with_different_bytes_is_not_provenance(self) -> None:
        report, _ = self.scan(b"%PDF-1.7 an older printing")
        self.assertEqual(report["counts"]["provenance_verified"], 0)
        self.assertEqual(report["provenance"][0]["status"], "bytes_differ")

    def test_a_renamed_file_is_checked_by_its_original_name(self) -> None:
        # The library renamed the file on intake and kept the official name only as
        # original_source_path (as with 'sf-328 (Aug 2026).pdf', held as 'SF 328 Aug
        # 2026.pdf'): the scan counts the link as known by that name, so it must still
        # make the byte check rather than call it known unchecked.
        root = Path(self._dir.name)
        library, registry, exclusions = fixture(root, with_exclusion=True)
        human = library / "HUMAN/FCL Orientation Handbook Aug 2026.pdf"
        human.parent.mkdir(parents=True)
        human.write_bytes(PDF)
        record = {"document_id": "fcl-handbook", "human_source_path": "HUMAN/FCL Orientation Handbook Aug 2026.pdf",
                  "original_source_path": "HUMAN/DCSA FCL_Orientation_Handbook_20260828.pdf"}
        (library / "documents.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
        with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
            report = discover(library, registry, root / "state", root / "q", download=True, exclusions_path=exclusions)
        self.assertEqual(report["counts"]["provenance_verified"], 1)
        row = report["provenance"][0]
        self.assertEqual((row["document_id"], row["status"], row["requested_url"]), ("fcl-handbook", "verified", HANDBOOK))
        self.assertEqual(report["counts"]["downloaded_to_quarantine"], 0)

    def rescan(self, root: Path) -> tuple[dict, list[str]]:
        """Scan again with the same state, noting every document downloaded."""
        fetched: list[str] = []

        class CountingFetcher(StubFetcher):
            def get(self, url: str) -> tuple[bytes, dict[str, str]]:
                if url.endswith(".pdf"):
                    fetched.append(url)
                return super().get(url)

        with mock.patch("library_custodian.discovery.Fetcher", CountingFetcher):
            report = discover(root / "library", root / "registry.json", root / "state", root / "q", download=True,
                              exclusions_path=root / "exclusions.json")
        return report, fetched

    def test_a_verified_document_is_not_downloaded_again(self) -> None:
        # The byte check downloads the whole file; once it matched, the next scan
        # probes the document by its headers like any other known document.
        _, root = self.scan(PDF)
        report, fetched = self.rescan(root)
        self.assertNotIn(HANDBOOK, fetched)
        self.assertEqual(report["provenance"], [])
        ledger = (root / "state/provenance/provenance.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(ledger), 1)

    def test_different_bytes_are_checked_again_on_every_scan(self) -> None:
        _, root = self.scan(b"%PDF-1.7 an older printing")
        report, fetched = self.rescan(root)
        self.assertIn(HANDBOOK, fetched)
        self.assertEqual(report["provenance"][0]["status"], "bytes_differ")

    def test_a_url_recorded_in_the_enriched_manifest_ends_the_name_check(self) -> None:
        # SF 901 (2026-12-15): the library holds the DoD CUI Program's copy, and the
        # Archivist recorded its dodcui.mil address, as it records every reviewed URL,
        # in the enriched manifest only. DCSA links the plain form under the same file
        # name; the bytes differ, so until the scan read that address it downloaded
        # DCSA's file and reported bytes_differ on every run.
        root = Path(self._dir.name)
        library, _, _ = fixture(root, with_exclusion=True)
        hold_without_url(library, b"%PDF-1.7 another agency's copy of the form")
        record_in_enriched(library, "fcl-handbook", "https://www.dodcui.mil/Portals/109/Documents/FCL_Handbook.pdf")
        report, fetched = self.rescan(root)
        self.assertNotIn(HANDBOOK, fetched)
        self.assertEqual(report["provenance"], [])
        self.assertEqual(report["counts"]["downloaded_to_quarantine"], 0)

    def test_the_loaders_count_a_url_recorded_in_the_enriched_manifest(self) -> None:
        root = Path(self._dir.name)
        library, _, _ = fixture(root, with_exclusion=True)
        hold_without_url(library, PDF)
        # no enriched manifest (a portable or test library): unchanged
        self.assertIn("dcsa fcl_orientation_handbook_20260828.pdf", load_unsourced_documents(library))
        record_in_enriched(library, "fcl-handbook", HANDBOOK)
        self.assertEqual(load_unsourced_documents(library), {})
        self.assertIn(canonicalize_url(HANDBOOK), load_known_documents(library)[1])

    def test_without_download_nothing_is_fetched_for_provenance(self) -> None:
        root = Path(self._dir.name)
        library, registry, exclusions = fixture(root, with_exclusion=True)
        hold_without_url(library, PDF)
        with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
            report = discover(library, registry, root / "state", root / "q", exclusions_path=exclusions)
        self.assertEqual(report["provenance"], [])
        self.assertFalse((root / "state/provenance").exists())


if __name__ == "__main__":
    unittest.main()
