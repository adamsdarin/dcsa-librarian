"""Policy Watch sources (added 2026-11-18): structured listings, scope, baselines,
detection-only sources, browser-only sources, recorded discards and the time zone
fallback. Every page here is synthetic; no network and no real library is touched.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from library_custodian.discovery import discover, needs_review, quarantine_filename, resolve_scopes, SOURCE_KINDS, WebItem
from library_custodian.exclusions import record_exclusion
from library_custodian.listings import (
    ecfr_latest_amendment,
    federal_register_documents,
    issuance_key,
    parse_issuance_tables,
    parse_rss,
    scope_decision,
)
from library_custodian.schedule import Schedule, local_zone, load_schedule


PROJECT = Path(__file__).resolve().parents[1]
LIST_URL = "https://www.esd.whs.mil/Directives/issuances/dodi/"


def issuance_page(rows: list[tuple[str, str, str, str, str, str]], dtm: bool = False) -> bytes:
    """A Directives Division table: (number, href, issued, subject, change, change date)."""
    header = "<tr><th>Issuance #</th><th>Issuance Date</th><th>Issuance Subject</th><th>CH #</th><th>CH Date</th>" + \
             ("<th>Exp Date</th>" if dtm else "") + "<th>OPR</th><th>SI Summary</th></tr>"
    body = "".join(
        f'<tr><td><p><a href="{href}" target="_blank">{number}</a></p></td><td align="right">{issued}</td><td><p>{subject}</p></td>'
        f'<td>{change}</td><td align="right">{change_date}</td>' + ('<td align="right">7/31/2027</td>' if dtm else "") +
        '<td><a href="mailto:office@example.mil">USW(I&amp;S)</a></td>'
        '<td><a href="#si-x">SI Summary</a><style>#si-x { color: red; }</style><div id="si-x">Summary text</div></td></tr>'
        for number, href, issued, subject, change, change_date in rows)
    return f"<html><body><table>{header}{body}</table><table><tr><td>USW(P&amp;R)</td></tr></table></body></html>".encode()


class TableParsingTests(unittest.TestCase):
    def test_rows_carry_the_listing_and_ignore_the_summary_modal(self) -> None:
        html = issuance_page([("DoDI 5200.02", "/Portals/54/x/520002p.pdf?ver=A", "3/21/2014", "DoD Personnel Security Program (PSP)", "CH 3", "9/24/2020")])
        [row] = parse_issuance_tables(html.decode(), LIST_URL, "I")
        self.assertEqual(row["listing_key"], "I 5200.02")
        self.assertEqual(row["url"], "https://www.esd.whs.mil/Portals/54/x/520002p.pdf?ver=A")
        self.assertEqual(row["listing"], {"number": "DoDI 5200.02", "subject": "DoD Personnel Security Program (PSP)", "issued": "2014-03-21",
                                          "change": "CH 3", "change_date": "2020-09-24", "url": row["url"]})

    def test_columns_are_found_by_header_so_the_dtm_table_reads_too(self) -> None:
        html = issuance_page([("DTM-24-004", "/d/DTM-24-004.PDF", "3/1/2024", "Facility Security Clearance Requirements", "", "")], dtm=True)
        [row] = parse_issuance_tables(html.decode(), LIST_URL)
        self.assertEqual(row["listing_key"], "DTM 24-004")
        self.assertEqual(row["listing"]["expires"], "2027-07-31")
        self.assertIsNone(row["listing"]["change"])

    def test_a_date_that_is_not_a_date_is_not_guessed(self) -> None:
        html = issuance_page([("DoDI 5200.48", "/p.pdf", "pending", "CUI", "", "")])
        self.assertIsNone(parse_issuance_tables(html.decode(), LIST_URL)[0]["listing"]["issued"])

    def test_issuance_keys(self) -> None:
        cases = {"DoDI 5200.02": "I 5200.02", "DoWI 5200.02": "I 5200.02", "DoDM 5200.02": "M 5200.02", "DoWM 5200.08, V2": "M 5200.08 V2",
                 "DoD 5220.22-M": "M 5220.22", "DoDI 1400.25, Volume 731": "I 1400.25 V731", "DTM-26-005": "DTM 26-005"}
        for number, key in cases.items():
            self.assertEqual(issuance_key(number), key, number)


class ScopeTests(unittest.TestCase):
    SCOPE = {"series": ["5200", "5220"], "numbers": ["DoDD 5105.42", "DoDI 1400.25 V731", "DoDI 8500.01"],
             "terms": ["personnel security", "SCI", "security clearance"], "exclude_terms": ["Range Clearance"]}

    def test_series_watchlist_and_terms(self) -> None:
        self.assertIsNone(scope_decision(self.SCOPE, "Physical security", "DoDM 5200.08"))
        self.assertIsNone(scope_decision(self.SCOPE, "DCSA charter", "DoDD 5105.42"))
        self.assertIsNone(scope_decision(self.SCOPE, "Cybersecurity", "DoDI 8500.01"))
        self.assertIsNone(scope_decision(self.SCOPE, "Suitability volume", "DoDI 1400.25, Volume 731"))
        self.assertEqual(scope_decision(self.SCOPE, "Another volume", "DoDI 1400.25, Volume 2001"), "out_of_scope")
        self.assertIsNone(scope_decision(self.SCOPE, "Rules for Security Clearances", "DoDI 3305.99"))
        self.assertEqual(scope_decision(self.SCOPE, "Force Health Protection", "DoDI 6200.04"), "out_of_scope")

    def test_a_term_is_a_whole_word(self) -> None:
        self.assertEqual(scope_decision(self.SCOPE, "Defense Science Board", "DoDD 5105.04"), "out_of_scope")
        self.assertIsNone(scope_decision(self.SCOPE, "Protection of SCI", "DoDM 3000.01"))

    def test_an_exclusion_wins(self) -> None:
        self.assertEqual(scope_decision(self.SCOPE, "Operational Range Clearance and Security Clearance", "DoDI 3200.16"), "excluded_term")

    def test_no_scope_keeps_everything(self) -> None:
        self.assertIsNone(scope_decision(None, "anything"))

    def test_named_scopes_resolve_and_an_unknown_name_fails(self) -> None:
        registry = {"scopes": {"s": {"terms": ["vetting"]}}}
        resolved = resolve_scopes({"id": "x", "scope": "s", "queries": [{"url": "u", "scope": "s"}, {"url": "v"}]}, registry)
        self.assertEqual(resolved["scope"], {"terms": ["vetting"]})
        self.assertEqual(resolved["queries"][0]["scope"], {"terms": ["vetting"]})
        with self.assertRaises(KeyError):
            resolve_scopes({"id": "x", "scope": "missing"}, registry)


class FeedAndApiTests(unittest.TestCase):
    def test_rss_items(self) -> None:
        items = parse_rss(b"<rss><channel><item><title>Personnel Vetting: DCSA Needs a Plan</title><link>https://www.gao.gov/products/gao-27-1</link>"
                          b"<description>&lt;p&gt;What GAO found&lt;/p&gt;</description><pubDate>Mon, 16 Nov 2026</pubDate></item></channel></rss>")
        self.assertEqual(items[0]["title"], "Personnel Vetting: DCSA Needs a Plan")
        self.assertEqual(items[0]["description"], "What GAO found")

    def test_federal_register_results_need_a_pdf(self) -> None:
        docs = federal_register_documents({"results": [
            {"document_number": "2026-1", "title": "National Industrial Security Program", "type": "Rule", "publication_date": "2026-11-02",
             "pdf_url": "https://www.govinfo.gov/content/pkg/FR-2026-11-02/pdf/2026-1.pdf", "agencies": [{"name": "Defense Department"}], "abstract": "Amends part 117."},
            {"document_number": "2026-2", "title": "No PDF yet"}]})
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["listing_key"], "FR 2026-1")
        self.assertEqual(docs[0]["listing"]["agencies"], ["Defense Department"])

    def test_ecfr_latest_amendment(self) -> None:
        self.assertEqual(ecfr_latest_amendment({"content_versions": [{"amendment_date": "2020-12-21"}, {"amendment_date": "2021-08-19"}]}), "2021-08-19")
        self.assertIsNone(ecfr_latest_amendment({"content_versions": []}))


class FakeFetcher:
    """Serves whatever the test puts in `pages`; records every request."""

    pages: dict[str, tuple[bytes, str]] = {}
    requests: list[str] = []
    heads: list[str] = []

    def __init__(self, **_kwargs: object) -> None:
        pass

    def get(self, url: str, accept: str | None = None) -> tuple[bytes, dict[str, str]]:
        type(self).requests.append(url)
        if url not in self.pages:
            raise OSError(f"not served in this test: {url}")
        body, content_type = self.pages[url]
        return body, {"content_type": content_type, "final_url": url, "etag": "", "last_modified": "", "content_length": "", "redirect_chain": []}

    def head(self, url: str) -> dict[str, str]:
        type(self).heads.append(url)
        return {"content_type": "application/pdf", "etag": "same", "last_modified": "", "content_length": "", "final_url": url}


def write_world(root: Path, sources: list[dict], scopes: dict | None = None) -> tuple[Path, Path]:
    library = root / "library"
    library.mkdir()
    (library / "documents.jsonl").write_text("", encoding="utf-8")
    (library / "START_HERE_FOR_ROBOTS.json").write_text(json.dumps({"documents": "documents.jsonl"}), encoding="utf-8")
    registry = root / "registry.json"
    registry.write_text(json.dumps({"settings": {"delay_seconds": 0}, "scopes": scopes or {}, "sources": sources}), encoding="utf-8")
    return library, registry


TABLE_SOURCE = {"id": "dod-dodi", "kind": "issuance_table", "url": LIST_URL, "allowed_domains": ["esd.whs.mil"], "issuance_type": "I",
                "scope": "dod", "watch_from_baseline": True, "authority_hint": "dod_issuance"}
SCOPES = {"dod": {"series": ["5200"]}}


class IssuanceWatchTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeFetcher.requests, FakeFetcher.heads = [], []

    def scan(self, root: Path, library: Path, registry: Path, rows: list, **kwargs) -> dict:
        FakeFetcher.pages = {LIST_URL: (issuance_page(rows), "text/html")}
        for row in rows:
            FakeFetcher.pages["https://www.esd.whs.mil" + row[1]] = (b"%PDF-1.7 issuance", "application/pdf")
        with patch("library_custodian.discovery.Fetcher", FakeFetcher):
            return discover(library, registry, root / "state", root / "quarantine", download=True, **kwargs)

    def test_a_first_scan_downloads_nothing_and_later_scans_take_only_what_moved(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [TABLE_SOURCE], SCOPES)
            psp = ("DoDI 5200.02", "/p/520002p.pdf?ver=A", "3/21/2014", "DoD Personnel Security Program", "CH 3", "9/24/2020")
            other = ("DoDI 6200.04", "/p/620004p.pdf", "11/5/2026", "Force Health Protection", "", "")
            first = self.scan(root, library, registry, [psp, other])
            source = first["sources"][0]
            self.assertEqual(first["counts"]["listed_before_watch"], 1)
            self.assertEqual(first["counts"]["downloaded_to_quarantine"], 0, "a baseline is not a back-fill")
            self.assertEqual(source["out_of_scope"], 1, "the health issuance is counted, not snapshotted")
            self.assertEqual(first["candidates"], [])

            # The same issuance revised: a new ?ver= token and a new change number.
            revised = ("DoDI 5200.02", "/p/520002p.pdf?ver=B", "3/21/2014", "DoD Personnel Security Program", "CH 4", "11/12/2026")
            added = ("DoDI 5200.48", "/p/520048p.pdf", "11/17/2026", "Controlled Unclassified Information (CUI)", "", "")
            second = self.scan(root, library, registry, [revised, added])
            changed = second["sources"][0]["changed_since_previous_scan"]
            self.assertEqual([c["listing_key"] for c in changed], ["I 5200.02"], "found by its number although its address changed")
            self.assertIn("listing_fingerprint", changed[0]["changed_fields"])
            self.assertEqual(second["counts"]["downloaded_to_quarantine"], 2)
            packages = sorted((root / "quarantine").rglob("*.intake.json"))
            rows = {json.loads(p.read_text())["listing_row"]["number"]: json.loads(p.read_text())["listing_row"] for p in packages}
            self.assertEqual(rows["DoDI 5200.02"]["change"], "CH 4")
            self.assertEqual(rows["DoDI 5200.48"]["issued"], "2026-11-17")
            self.assertNotIn("https://www.esd.whs.mil/p/620004p.pdf", FakeFetcher.requests, "an out-of-scope row is never fetched")

            third = self.scan(root, library, registry, [added])
            self.assertEqual(third["sources"][0]["removed_listing_keys_since_previous_scan"], ["I 5200.02"])

    def test_backfill_offers_what_was_listed_before_the_watch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [TABLE_SOURCE], SCOPES)
            psp = ("DoDI 5200.02", "/p/520002p.pdf", "3/21/2014", "DoD Personnel Security Program", "CH 3", "9/24/2020")
            report = self.scan(root, library, registry, [psp], backfill=True)
            self.assertEqual(report["counts"]["downloaded_to_quarantine"], 1)

    def test_a_listing_page_that_no_longer_parses_is_an_error_not_an_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [TABLE_SOURCE], SCOPES)
            FakeFetcher.pages = {LIST_URL: (b"<html><p>Moved</p></html>", "text/html")}
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                report = discover(library, registry, root / "state", root / "quarantine")
            self.assertEqual(report["sources"][0]["status"], "error")


class DetectOnlyAndBrowserOnlyTests(unittest.TestCase):
    ECFR = {"id": "ecfr", "kind": "ecfr_versions", "url": "https://www.ecfr.gov/api/versioner/v1/versions/title-32.json", "allowed_domains": ["ecfr.gov"],
            "title": 32, "parts": ["117"], "acquire": False}
    VERSIONS = "https://www.ecfr.gov/api/versioner/v1/versions/title-32.json?part=117"

    def setUp(self) -> None:
        FakeFetcher.requests, FakeFetcher.heads = [], []

    def test_ecfr_reports_a_later_amendment_and_never_fetches_text(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [self.ECFR])
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                FakeFetcher.pages = {self.VERSIONS: (json.dumps({"content_versions": [{"amendment_date": "2021-08-19"}]}).encode(), "application/json")}
                first = discover(library, registry, root / "state", root / "quarantine", download=True)
                FakeFetcher.pages = {self.VERSIONS: (json.dumps({"content_versions": [{"amendment_date": "2027-01-04"}]}).encode(), "application/json")}
                second = discover(library, registry, root / "state", root / "quarantine", download=True)
            self.assertEqual(first["candidates"], [])
            self.assertEqual(second["counts"]["detect_only"], 1)
            [candidate] = second["candidates"]
            self.assertEqual(candidate["listing"]["latest_amendment_date"], "2027-01-04")
            self.assertEqual(second["counts"]["downloaded_to_quarantine"], 0)
            self.assertEqual(FakeFetcher.heads, [])
            self.assertEqual(set(FakeFetcher.requests), {self.VERSIONS}, "only the versions API, which robots.txt allows")

    def test_a_browser_only_source_is_listed_and_not_reported_as_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [{"id": "ig", "browser_only": True, "url": "https://www.dodig.mil/reports.html/", "allowed_domains": ["dodig.mil"]}])
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                report = discover(library, registry, root / "state", root / "quarantine")
            self.assertEqual(report["sources"], [])
            self.assertEqual(report["browser_only_sources"][0]["source_id"], "ig")
            self.assertEqual(FakeFetcher.requests, [])

    def test_a_feed_item_out_of_scope_costs_no_request(self) -> None:
        feed = "https://www.gao.gov/rss/reports.xml"
        source = {"id": "gao", "kind": "rss", "url": feed, "allowed_domains": ["gao.gov"], "document_pattern": r"^/assets/gao-\d{2}-\d+\.pdf$",
                  "scope": {"terms": ["personnel vetting"]}, "watch_from_baseline": True}
        rss = (b"<rss><channel><item><title>Medicare Fraud Risks</title><link>https://www.gao.gov/products/gao-27-1</link></item>"
               b"<item><title>Personnel Vetting: Backlog</title><link>https://www.gao.gov/products/gao-27-2</link></item></channel></rss>")
        page = (b'<a href="/assets/gao-27-2-highlights.pdf">Highlights</a><a href="/assets/gao-27-2.pdf">Full Report</a>')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [source])
            FakeFetcher.pages = {feed: (rss, "application/rss+xml"), "https://www.gao.gov/products/gao-27-2": (page, "text/html")}
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                report = discover(library, registry, root / "state", root / "quarantine")
            self.assertNotIn("https://www.gao.gov/products/gao-27-1", FakeFetcher.requests)
            self.assertEqual(report["sources"][0]["out_of_scope"], 1)
            self.assertEqual(report["sources"][0]["documents_seen"], 1)
            self.assertEqual(report["counts"]["listed_before_watch"], 1, "the report PDF, not the highlights")


class QuarantineNameTests(unittest.TestCase):
    def test_a_download_address_without_an_extension_gets_one(self) -> None:
        self.assertEqual(quarantine_filename("13208", {"final_url": "https://www.odni.gov/wp-content/uploads/ICD-124.pdf"}), "ICD-124.pdf")
        self.assertEqual(quarantine_filename("memo-slug", {"final_url": "https://www.opm.gov/chcoc/latest-memos/memo-slug/", "content_type": "text/html"}), "memo-slug.html")
        self.assertEqual(quarantine_filename("260930 VOI Newsletter.pdf", {}), "260930 VOI Newsletter.pdf")

    def test_needs_review_ignores_a_document_listed_before_the_watch_until_it_moves(self) -> None:
        item = WebItem("s", "https://x.gov/a.pdf", "a", "a.pdf", "listed_before_watch", "", "", "unverified", change_signal="unchanged")
        self.assertFalse(needs_review(item))
        item.change_signal = "changed"
        self.assertTrue(needs_review(item))


class ExclusionTests(unittest.TestCase):
    URL = "https://www.gao.gov/assets/gao-27-1.pdf"

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.exclusions = self.root / "config" / "catalog_exclusions.json"
        self.exclusions.parent.mkdir()
        self.exclusions.write_text(json.dumps({"schema_version": "1.0", "note": "kept", "exclusions": []}), encoding="utf-8")
        self.quarantine = self.root / "quarantine"
        folder = self.quarantine / "run" / "gao"
        folder.mkdir(parents=True)
        self.file = folder / "gao-27-1.pdf"
        self.file.write_bytes(b"%PDF report")
        self.package = folder / "gao-27-1.pdf.intake.json"
        self.package.write_text(json.dumps({"requested_source_uri": self.URL, "resolved_source_uri": self.URL}), encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_a_discard_is_recorded_and_its_quarantined_copy_removed(self) -> None:
        result = record_exclusion(self.exclusions, self.URL, "Medicare fraud risk report; no vetting content.", "policy watch agent",
                                  title="Medicare Fraud Risks", source_id="gao-reports", quarantined=self.file, quarantine_dir=self.quarantine,
                                  today=date(2026, 11, 18))
        self.assertEqual(result["status"], "excluded")
        data = json.loads(self.exclusions.read_text())
        self.assertEqual(data["note"], "kept")
        self.assertEqual(data["exclusions"], [{"url": self.URL, "reason": "Medicare fraud risk report; no vetting content.", "decided_at": "2026-11-18",
                                               "decided_by": "policy watch agent", "title": "Medicare Fraud Risks", "source_id": "gao-reports"}])
        self.assertFalse(self.file.exists() or self.package.exists())
        again = record_exclusion(self.exclusions, self.URL, "Medicare fraud risk report; no vetting content.", "policy watch agent")
        self.assertEqual(again["status"], "already_excluded")
        self.assertEqual(len(json.loads(self.exclusions.read_text())["exclusions"]), 1)

    def test_refusals_change_nothing(self) -> None:
        before = self.exclusions.read_text()
        with self.assertRaises(ValueError):
            record_exclusion(self.exclusions, self.URL, "off topic", "agent")
        with self.assertRaises(ValueError):
            record_exclusion(self.exclusions, "https://www.gao.gov/assets/other.pdf", "A different report entirely.", "agent",
                             quarantined=self.file, quarantine_dir=self.quarantine)
        outside = self.root / "library-file.pdf"
        outside.write_bytes(b"x")
        with self.assertRaises(ValueError):
            record_exclusion(self.exclusions, self.URL, "Medicare fraud risk report.", "agent", quarantined=outside, quarantine_dir=self.quarantine)
        self.assertEqual(before, self.exclusions.read_text())
        self.assertTrue(self.file.exists() and outside.exists())


class RegistryAndScheduleTests(unittest.TestCase):
    """The real config files: every source reads, every scope resolves, every job's sources exist."""

    def test_the_registry_is_consistent(self) -> None:
        registry = json.loads((PROJECT / "config" / "source_registry.json").read_text(encoding="utf-8-sig"))
        ids = [source["id"] for source in registry["sources"]]
        self.assertEqual(len(ids), len(set(ids)))
        for source in registry["sources"]:
            resolved = resolve_scopes(source, registry)
            self.assertIn(resolved.get("kind", "links"), SOURCE_KINDS, source["id"])
            if resolved.get("kind") == "federal_register":
                self.assertTrue(resolved["queries"], source["id"])
        schedule = load_schedule(PROJECT / "config" / "schedule.json")
        for job in schedule.jobs:
            for source_id in job.sources:
                self.assertIn(source_id, ids, f"job {job.id} names unknown source {source_id}")
        self.assertTrue((PROJECT / "config" / "triage_rubric.json").is_file())

    def test_a_missing_time_zone_database_falls_back_to_the_declared_offset(self) -> None:
        schedule = Schedule(timezone_name="Not/AZone", utc_offset_hours=-5, jobs=())
        zone, note = local_zone(schedule)
        self.assertEqual(zone.utcoffset(None).total_seconds(), -5 * 3600)
        self.assertIn("tzdata", note)
        self.assertIsNone(local_zone(Schedule(timezone_name="UTC", utc_offset_hours=0, jobs=()))[1])


if __name__ == "__main__":
    unittest.main()
