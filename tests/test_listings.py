"""Policy Watch sources (added 2026-11-18): structured listings, scope, baselines,
detection-only sources, browser-only sources, recorded discards and the time zone
fallback; and the forms watch (2026-12-01), read from saved synthetic fixtures under
tests/fixtures/forms. Every page here is synthetic; no network and no real library
is touched.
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
    edition_date,
    federal_register_documents,
    form_key,
    issuance_key,
    parse_forms_table,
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

    # Policy Watch R39 (2026-12-04): file types, and one source leaving another's documents to it
    def test_extensions_keep_only_those_file_types_when_the_address_is_known(self) -> None:
        scope = {"terms": ["Part 204"], "extensions": [".pdf"]}
        self.assertIsNone(scope_decision(scope, "Overhaul Part 204", url="https://x.mil/d/Part204.PDF?ver=1"))
        self.assertEqual(scope_decision(scope, "Overhaul Part 204", url="https://x.mil/d/Part204.docx"), "excluded_extension")
        self.assertEqual(scope_decision(scope, "Overhaul Part 204", url="https://x.mil/d/part-204"), "excluded_extension")
        self.assertIsNone(scope_decision(scope, "Overhaul Part 204"))  # a caller with no address (rss, forms) is not filtered

    def test_exclude_scope_leaves_its_documents_to_the_other_scope(self) -> None:
        security = {"series": ["5200", "5205"]}
        cyber = {"numbers": ["DoDI 8510.01"], "terms": ["cybersecurity"], "exclude_scope": security}
        self.assertIsNone(scope_decision(cyber, "Risk Management Framework", "DoDI 8510.01"))
        self.assertEqual(scope_decision(cyber, "DoD Supply Chain Risk Management and cybersecurity", "DoDI 5205.13"), "covered_by_other_scope")
        self.assertEqual(scope_decision(cyber, "Force Health Protection", "DoDI 6200.04"), "out_of_scope")

    def test_exclude_scope_resolves_by_name_without_changing_the_registry(self) -> None:
        registry = {"scopes": {"security": {"series": ["5200"]}, "cyber": {"terms": ["cybersecurity"], "exclude_scope": "security"}}}
        resolved = resolve_scopes({"id": "x", "scope": "cyber"}, registry)
        self.assertEqual(resolved["scope"]["exclude_scope"], {"series": ["5200"]})
        self.assertEqual(registry["scopes"]["cyber"]["exclude_scope"], "security")
        with self.assertRaises(KeyError):
            resolve_scopes({"id": "x", "scope": {"exclude_scope": "missing"}}, registry)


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

    def test_ecfr_watches_a_subpart_and_a_single_section_on_their_own(self) -> None:
        # FAR Part 52 changes for unrelated clauses all the time, so one clause is
        # watched by itself; a subpart likewise.
        source = {"id": "ecfr48", "kind": "ecfr_versions", "url": "https://www.ecfr.gov/api/versioner/v1/versions/title-48.json",
                  "allowed_domains": ["ecfr.gov"], "title": 48, "subparts": ["4.4"], "sections": ["52.204-21"], "acquire": False}
        subpart = "https://www.ecfr.gov/api/versioner/v1/versions/title-48.json?subpart=4.4"
        section = "https://www.ecfr.gov/api/versioner/v1/versions/title-48.json?section=52.204-21"

        def versions(date: str) -> tuple[bytes, str]:
            return json.dumps({"content_versions": [{"amendment_date": date}]}).encode(), "application/json"

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [source])
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                FakeFetcher.pages = {subpart: versions("2022-08-10"), section: versions("2021-12-06")}
                first = discover(library, registry, root / "state", root / "quarantine", download=True)
                FakeFetcher.pages = {subpart: versions("2022-08-10"), section: versions("2027-02-01")}
                second = discover(library, registry, root / "state", root / "quarantine", download=True)
        self.assertEqual(first["candidates"], [])
        self.assertEqual(first["sources"][0]["documents_seen"], 2)
        [candidate] = second["candidates"]
        self.assertEqual(candidate["listing"]["citation"], "48 CFR 52.204-21")
        self.assertEqual(candidate["listing"]["latest_amendment_date"], "2027-02-01")
        self.assertEqual(candidate["listing"]["url"], "https://www.ecfr.gov/current/title-48/section-52.204-21")
        self.assertEqual(second["counts"]["downloaded_to_quarantine"], 0)
        self.assertEqual(set(FakeFetcher.requests), {subpart, section}, "only the versions API, one request per unit")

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


FORMS = PROJECT / "tests" / "fixtures" / "forms"
WHS_LIST = "https://www.esd.whs.mil/Directives/forms/dd0001_0499/"
WHS = "https://www.esd.whs.mil"
GSA_LIST = "https://www.gsa.gov/forms-library"
OPM_LIST = "https://www.opm.gov/forms/standard-forms/"


def fixture(name: str) -> str:
    return (FORMS / name).read_text(encoding="utf-8")


class FormsParsingTests(unittest.TestCase):
    """Forms watch (owner, 2026-12-01): the three publishers' listing tables, from saved synthetic fixtures."""

    def test_whs_rows_link_the_form_page_and_carry_the_row(self) -> None:
        rows = {row["form"]: row for row in parse_forms_table(fixture("whs-dd-forms-listing.html"), WHS_LIST)}
        self.assertEqual(list(rows), ["DD 61", "DD 254", "DD 441", "DD 441-1", "DD 2501"], "a row with no link is skipped, the layout table ignored")
        dd254 = rows["DD 254"]
        self.assertEqual(dd254["link"], WHS + "/Directives/forms/dd0001_0499/DD254/", "the number cell's page, not the title's instructions")
        self.assertEqual(dd254["listing"], {"number": "DD254", "form": "DD 254",
                                            "title": "Department of Defense Contract Security Classification Specification (Instructions)",
                                            "edition": "4/1/2018", "edition_date": "2018-04-01", "controlled": False, "opr": "DCSA"})
        self.assertFalse(rows["DD 441-1"]["listing"]["controlled"])
        self.assertTrue(rows["DD 2501"]["listing"]["controlled"])
        self.assertEqual(rows["DD 2501"]["listing"]["opr"], "USW(I&S)")

    def test_gsa_rows_link_the_title_and_read_a_revision_month(self) -> None:
        rows = {row["form"]: row for row in parse_forms_table(fixture("gsa-forms-library.html"), GSA_LIST)}
        self.assertEqual(rows["SF 312"]["link"], "https://www.gsa.gov/reference/forms/classified-information-nondisclosure-agreement-1")
        self.assertEqual(rows["SF 312"]["listing"], {"number": "SF312", "form": "SF 312", "title": "Classified Information Nondisclosure Agreement",
                                                     "edition": "12/2023", "edition_date": "2023-12"})
        self.assertIsNone(rows["SF 86C"]["listing"]["edition_date"], "Obsolete is kept as stated, never read as a date")

    def test_opm_rows_link_the_file_and_state_no_date(self) -> None:
        rows = {row["form"]: row for row in parse_forms_table(fixture("opm-standard-forms.html"), OPM_LIST)}
        self.assertEqual(list(rows), ["SF 85", "SF 86"])
        self.assertEqual(rows["SF 86"]["link"], "https://www.opm.gov/forms/pdf_fill/sf86.pdf")
        self.assertEqual(rows["SF 86"]["listing"], {"number": "SF 86", "form": "SF 86", "title": "Questionnaire for National Security Positions (2016)"})

    def test_form_keys_and_dates(self) -> None:
        cases = {"DD254": "DD 254", "DD 0254": "DD 254", "DD441-1": "DD 441-1", "DD 441-1": "DD 441-1", "DD2962v2": "DD 2962V2",
                 "SF312": "SF 312", "SF-86": "SF 86", "SF 85P-S": "SF 85P-S", "Download file [PDF - 693 KB]": "DOWNLOAD FILE [PDF - 693 KB]"}
        for number, key in cases.items():
            self.assertEqual(form_key(number), key, number)
        self.assertEqual(edition_date("4/1/2018"), "2018-04-01")
        self.assertEqual(edition_date("04/2001"), "2001-04")
        self.assertIsNone(edition_date("Obsolete"))

    def test_a_form_watchlist_matches_exactly(self) -> None:
        scope = {"forms": ["DD 441", "SF 86"]}
        self.assertIsNone(scope_decision(scope, "Security Agreement", form="DD441"))
        self.assertEqual(scope_decision(scope, "Appendix", form="DD441-1"), "out_of_scope")
        self.assertEqual(scope_decision(scope, "Certification", form="SF86C"), "out_of_scope")
        self.assertEqual(scope_decision(scope, "an issuance with no form number", "DoDI 5200.02"), "out_of_scope")


class FormsWatchTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeFetcher.requests, FakeFetcher.heads = [], []

    @staticmethod
    def whs_pages(listing: str) -> dict[str, tuple[bytes, str]]:
        page = fixture("whs-dd-form-page.html")
        pages = {
            WHS_LIST: (listing.encode(), "text/html"),
            WHS + "/Directives/forms/dd0001_0499/DD254/": (page.encode(), "text/html"),
            WHS + "/Directives/forms/dd0001_0499/DD441/": (page.replace("dd0254", "dd0441").replace("DD 254", "DD 441").encode(), "text/html"),
            WHS + "/Directives/forms/dd0001_0499/DD441-1/": (page.replace("dd0254", "dd0441-1").replace("DD 254", "DD 441-1").encode(), "text/html"),
            WHS + "/Directives/forms/dd2500_2999/DD2501/": (fixture("whs-dd-controlled-form-page.html").encode(), "text/html"),
        }
        for name in ("dd0254", "dd0441", "dd0441-1"):
            pages[f"{WHS}/Portals/54/Documents/DD/forms/dd/{name}.pdf"] = (b"%PDF-1.7 form", "application/pdf")
        return pages

    def test_dd_forms_watch_the_listed_file_and_a_controlled_form_through_its_row(self) -> None:
        source = {"id": "dod-forms", "kind": "forms_table", "url": WHS_LIST, "allowed_domains": ["esd.whs.mil"],
                  "document_pattern": "^/Portals/54/Documents/DD/forms/dd/", "scope": "dd", "watch_from_baseline": True, "authority_hint": "dod_form"}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [source], {"dd": {"forms": ["DD 254", "DD 441", "DD 441-1", "DD 2501"]}})
            listing = fixture("whs-dd-forms-listing.html")
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                FakeFetcher.pages = self.whs_pages(listing)
                first = discover(library, registry, root / "state", root / "quarantine", download=True)
                self.assertNotIn(WHS + "/Directives/forms/dd0001_0499/DD61/", FakeFetcher.requests, "a form outside the watchlist costs no request")
                self.assertEqual(first["sources"][0]["out_of_scope"], 1)
                self.assertEqual(first["counts"]["listed_before_watch"], 3)
                self.assertEqual(first["counts"]["detect_only"], 1)
                self.assertEqual(first["counts"]["downloaded_to_quarantine"], 0, "a baseline is not a back-fill")
                self.assertEqual(first["candidates"], [])
                snapshot = json.loads((root / "state" / "snapshots" / "dod-forms.json").read_text())["documents"]
                self.assertIn(WHS + "/Portals/54/Documents/DD/forms/dd/dd0254.pdf", snapshot, "the form, not its instructions")
                self.assertNotIn(WHS + "/Portals/54/Documents/DD/forms/dd/dd0254-Inst.pdf", snapshot)
                self.assertIn(WHS + "/Directives/forms/dd2500_2999/DD2501/", snapshot, "a form with no file is tracked by its page")
                self.assertNotIn(WHS + "/Directives/forms/dd2500_2999/DD2501/", FakeFetcher.heads, "detection only: never probed")

                # New editions of DD 254 and of the controlled DD 2501.
                FakeFetcher.pages = self.whs_pages(listing.replace("4/1/2018", "11/20/2026").replace("3/31/2023", "11/20/2026"))
                second = discover(library, registry, root / "state", root / "quarantine", download=True)
            changed = second["sources"][0]["changed_since_previous_scan"]
            self.assertEqual(sorted(entry["listing_key"] for entry in changed), ["DD 2501", "DD 254"])
            self.assertEqual(second["counts"]["downloaded_to_quarantine"], 1, "only the form with a file is downloaded")
            [package] = [json.loads(path.read_text()) for path in (root / "quarantine").rglob("*.intake.json")]
            self.assertEqual(package["requested_source_uri"], WHS + "/Portals/54/Documents/DD/forms/dd/dd0254.pdf")
            self.assertEqual(package["listing_row"]["edition_date"], "2026-11-20")
            self.assertEqual(package["listing_row"]["page"], WHS + "/Directives/forms/dd0001_0499/DD254/")
            controlled = next(candidate for candidate in second["candidates"] if candidate["listing_key"] == "DD 2501")
            self.assertEqual(controlled["status"], "detect_only")
            self.assertIsNone(controlled["listing"]["url"])

    def test_gsa_and_opm_forms(self) -> None:
        sources = [
            {"id": "gsa-forms", "kind": "forms_table", "url": GSA_LIST, "allowed_domains": ["gsa.gov"], "document_pattern": "^/system/files/",
             "scope": {"forms": ["SF 312", "SF 700"]}, "watch_from_baseline": True},
            {"id": "opm-forms", "kind": "forms_table", "url": OPM_LIST, "allowed_domains": ["opm.gov"], "document_pattern": "^/forms/",
             "scope": {"forms": ["SF 86"]}, "watch_from_baseline": True},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, sources)
            FakeFetcher.pages = {
                GSA_LIST: (fixture("gsa-forms-library.html").encode(), "text/html"),
                "https://www.gsa.gov/reference/forms/classified-information-nondisclosure-agreement-1": (fixture("gsa-form-page.html").encode(), "text/html"),
                "https://www.gsa.gov/reference/forms/security-container-information":
                    (b"<main><p>Form Number: SF700</p><p>Order it through GSA Global Supply.</p><a href='/forms'>Search</a></main>", "text/html"),
                OPM_LIST: (fixture("opm-standard-forms.html").encode(), "text/html"),
            }
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                report = discover(library, registry, root / "state", root / "quarantine")
            by_id = {source["source_id"]: source for source in report["sources"]}
            self.assertEqual((by_id["gsa-forms"]["documents_seen"], by_id["gsa-forms"]["out_of_scope"]), (2, 3), "SF 86 is watched at OPM, not here")
            self.assertEqual((by_id["opm-forms"]["documents_seen"], by_id["opm-forms"]["out_of_scope"]), (1, 1))
            self.assertEqual(report["counts"]["detect_only"], 1, "SF 700 has no file on its page")
            gsa = json.loads((root / "state" / "snapshots" / "gsa-forms.json").read_text())["documents"]
            self.assertIn("https://www.gsa.gov/system/files/2024-06/SF312-23.pdf", gsa)
            self.assertNotIn("https://www.gsa.gov/reference/forms/questionnaire-for-national-security-positions", FakeFetcher.requests)
            self.assertEqual([url for url in FakeFetcher.requests if "opm.gov" in url], [OPM_LIST], "OPM links the file: no second request")
            self.assertIn("https://www.opm.gov/forms/pdf_fill/sf86.pdf", FakeFetcher.heads)

    def test_a_forms_page_that_no_longer_parses_is_an_error(self) -> None:
        source = {"id": "gsa-forms", "kind": "forms_table", "url": GSA_LIST, "allowed_domains": ["gsa.gov"], "scope": {"forms": ["SF 312"]}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library, registry = write_world(root, [source])
            FakeFetcher.pages = {GSA_LIST: (b"<html><p>Search the forms library</p></html>", "text/html")}
            with patch("library_custodian.discovery.Fetcher", FakeFetcher):
                report = discover(library, registry, root / "state", root / "quarantine")
            self.assertEqual(report["sources"][0]["status"], "error")
            self.assertFalse((root / "state" / "snapshots" / "gsa-forms.json").exists(), "no baseline from a page that did not parse")


class RegistryAndScheduleTests(unittest.TestCase):
    """The real config files: every source reads, every scope resolves, every job's sources exist."""

    def test_no_source_is_in_two_policy_watch_jobs(self) -> None:
        schedule = load_schedule(PROJECT / "config" / "schedule.json")
        owner: dict[str, str] = {}
        for job in schedule.jobs:
            if job.id.startswith("policy-watch-"):
                for source_id in job.sources:
                    self.assertNotIn(source_id, owner, f"{source_id} is in {owner.get(source_id)} and {job.id}")
                    owner[source_id] = job.id

    def test_the_forms_watch_covers_the_owners_watchlist_and_nothing_unscoped(self) -> None:
        registry = json.loads((PROJECT / "config" / "source_registry.json").read_text(encoding="utf-8-sig"))
        sources = {source["id"]: resolve_scopes(source, registry) for source in registry["sources"]}
        job = load_schedule(PROJECT / "config" / "schedule.json").job("policy-watch-forms")
        watched = set()
        for source_id in job.sources:
            source = sources[source_id]
            self.assertEqual(source["kind"], "forms_table", source_id)
            self.assertTrue(source["scope"]["forms"], f"{source_id} must be scoped to the watchlist")
            self.assertTrue(source["watch_from_baseline"], source_id)
            watched |= {form_key(form) for form in source["scope"]["forms"]}
        owners = {"DD 254", "DD 441", "DD 441-1", "DD 2345", "DD 2501", "SF 312", "SF 328", "SF 700", "SF 701", "SF 702", "SF 714", "SF 86"}
        self.assertLessEqual(owners, watched)

    def test_the_cdse_toolkits_leave_out_posters_and_office_files(self) -> None:
        registry = json.loads((PROJECT / "config" / "source_registry.json").read_text(encoding="utf-8-sig"))
        scope = next(s for s in registry["sources"] if s["id"] == "cdse-toolkits")["scope"]
        base = "https://www.cdse.edu/Portals/124/Documents/"
        self.assertIsNone(scope_decision(scope, "Verbal Elicitation", url=base + "jobaids/ci/SAR_Indicators.pdf"))
        self.assertEqual(scope_decision(scope, "Supply Chain", url=base + "posters/small/SupplyChain.pdf"), "excluded_path")
        self.assertEqual(scope_decision(scope, "Supply Chain", url=base + "Posters/large/Infamous%20Spies.pdf"), "excluded_path")
        self.assertEqual(scope_decision(scope, "CNWDI Briefing", url=base + "jobaids/CNWDI-Brief.doc"), "excluded_extension")
        self.assertIsNone(scope_decision({"exclude_paths": ["/a/"]}, "no address given"))

    def test_the_cdse_insider_threat_job_aids_are_pdfs_only(self) -> None:
        registry = json.loads((PROJECT / "config" / "source_registry.json").read_text(encoding="utf-8-sig"))
        source = next(s for s in registry["sources"] if s["id"] == "cdse-job-aids-insider-threat")
        scope = resolve_scopes(source, registry)["scope"]
        base = "https://www.cdse.edu/Portals/124/Documents/jobaids/insider/"
        self.assertIsNone(scope_decision(scope, "A job aid", url=base + "Job_Aid.PDF"))
        self.assertEqual(scope_decision(scope, "Command brief", url=base + "command-brief.pptx"), "excluded_extension")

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
