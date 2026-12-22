from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from library_custodian.discovery import canonicalize_url, discover, domain_allowed, extract_links, infer_filename, is_document_link


class DiscoveryTests(unittest.TestCase):
    def test_extracts_and_normalizes_links(self) -> None:
        html = '<a href="/docs/Aid.pdf">Aid PDF</a><a href="https://evil.example/bad.pdf">bad</a>'
        links = extract_links(html, "https://www.dcsa.mil/resources/")
        self.assertEqual(links[0]["url"], "https://www.dcsa.mil/docs/Aid.pdf")
        self.assertTrue(domain_allowed(links[0]["url"], ["dcsa.mil"]))
        self.assertFalse(domain_allowed(links[1]["url"], ["dcsa.mil"]))

    def test_doha_fileid_uses_anchor_filename(self) -> None:
        url = "https://doha.ogc.osd.mil/path/FileId/254155/"
        self.assertTrue(is_document_link(url, "25-00138.h1.pdf"))
        self.assertEqual(infer_filename(url, "25-00138.h1.pdf"), "25-00138.h1.pdf")

    def test_canonicalize_drops_fragment(self) -> None:
        self.assertEqual(canonicalize_url("HTTPS://WWW.DCSA.MIL//a///b#top"), "https://www.dcsa.mil/a/b")


class UrlEncodingTests(unittest.TestCase):
    """DCSA publishes filenames with spaces; urllib refuses raw spaces.

    Observed live on 2026-09-07: 13 of 15 documents in the FCL section failed
    their HEAD probe with "URL can't contain control characters", including the
    FCL Orientation Handbook. Every VOI newsletter has the same shape. The
    documents were discoverable but could never be verified or downloaded.
    """

    HANDBOOK = "https://www.dcsa.mil/Portals/128/Documents/CTP/FC/DCSA FCL_Orientation_Handbook_20260828.pdf"
    ENCODED = "https://www.dcsa.mil/Portals/128/Documents/CTP/FC/DCSA%20FCL_Orientation_Handbook_20260828.pdf"

    def test_a_space_is_encoded_so_the_document_can_be_requested(self) -> None:
        self.assertEqual(canonicalize_url(self.HANDBOOK), self.ENCODED)

    def test_an_already_encoded_url_is_not_encoded_twice(self) -> None:
        self.assertEqual(canonicalize_url(self.ENCODED), self.ENCODED)
        self.assertNotIn("%2520", canonicalize_url(self.ENCODED))

    def test_both_spellings_are_one_document(self) -> None:
        self.assertEqual(canonicalize_url(self.HANDBOOK), canonicalize_url(self.ENCODED))

    def test_the_filename_still_decodes_for_manifest_matching(self) -> None:
        # the manifest records human filenames, spaces and all
        self.assertEqual(
            infer_filename(canonicalize_url(self.HANDBOOK), ""),
            "DCSA FCL_Orientation_Handbook_20260828.pdf",
        )

    def test_a_query_string_survives_intact(self) -> None:
        url = (
            "https://www.federalregister.gov/api/v1/documents.json?per_page=100"
            "&conditions%5Bagencies%5D%5B%5D=defense-counterintelligence-and-security-agency"
        )
        self.assertEqual(canonicalize_url(url), url)


class LiveFailureRegressionTests(unittest.TestCase):
    """The exact URLs that failed on a real machine, 2026-09-07.

    All 13 raised InvalidURL from http.client, which refuses any path holding a
    character in [\\x00-\\x20\\x7f]. Asserting the invariant rather than calling
    http.client's private validator keeps this stable across versions.
    """

    DISALLOWED = re.compile(r"[\x00-\x20\x7f]")

    FAILED_ON_2026_09_07 = [
        "https://www.dcsa.mil/Portals/128/Documents/CTP/FC/DCSA FCL_Orientation_Handbook_20260828.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/DCSA FCL_Orientation_Handbook_20260828.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - Organizational Charts By Business Structure.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - DD441.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Quick Start Guide for the FCL Process.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - KMP Authorities By Position.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - FCL Pages Common Errors.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - PKI, ECA, and Access to NCAISS.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - Exclusion Resolutions.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - FCL Package RFI and Discontinue Process.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - Business Structure Slick Sheets.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - SF328.pdf",
        "https://www.dcsa.mil/Portals/128/Documents/CTP/fc/Job Aid - Common Acronyms.pdf",
    ]

    SUCCEEDED_ON_2026_09_07 = (
        "https://www.dcsa.mil/Portals/128/Documents/about/err/DCSA%20Strategic%20Execution%20Plan.pdf"
    )

    def test_every_url_that_failed_is_now_requestable(self) -> None:
        for url in self.FAILED_ON_2026_09_07:
            with self.subTest(url=url):
                # the fixture must really be the problematic shape
                self.assertRegex(url, self.DISALLOWED)
                self.assertNotRegex(canonicalize_url(url), self.DISALLOWED)

    def test_the_one_that_worked_is_not_broken_by_the_fix(self) -> None:
        canonical = canonicalize_url(self.SUCCEEDED_ON_2026_09_07)
        self.assertNotRegex(canonical, self.DISALLOWED)
        self.assertNotIn("%2520", canonical)
        self.assertEqual(canonical, self.SUCCEEDED_ON_2026_09_07)


class CrossPageDeduplicationTests(unittest.TestCase):
    """A document linked from several pages is one document, not several.

    Observed live on 2026-09-07: the FCL handbook was reported four times from a
    two-page crawl, because links were deduplicated within a page but not across
    the crawl.
    """

    HANDBOOK = "https://www.dcsa.mil/Portals/128/Documents/CTP/FC/handbook.pdf"

    class TwoPageFetcher:
        def __init__(self, **_kwargs: object) -> None:
            pass

        def get(self, url: str) -> tuple[bytes, dict[str, str]]:
            body = (
                '<a href="/FCL/second/">Second page</a>'
                '<a href="/Portals/128/Documents/CTP/FC/handbook.pdf">Handbook</a>'
            )
            return body.encode(), {"content_type": "text/html", "final_url": url, "etag": "", "last_modified": "", "content_length": ""}

        def head(self, url: str) -> dict[str, str]:
            return {"content_type": "application/pdf", "etag": "v1", "last_modified": "", "content_length": "", "final_url": url}

    def test_a_document_linked_from_two_pages_is_recorded_once(self) -> None:
        from library_custodian.discovery import _crawl_source

        source = {
            "id": "dcsa-fcl",
            "url": "https://www.dcsa.mil/FCL/first/",
            "allowed_domains": ["dcsa.mil"],
            "crawl_path_prefix": "/FCL/",
            "max_depth": 1,
            "max_pages": 5,
        }
        documents, pages = _crawl_source(source, self.TwoPageFetcher())
        self.assertEqual(len(pages), 2, "the fixture must actually crawl two pages")
        self.assertEqual([doc["url"] for doc in documents], [self.HANDBOOK])


if __name__ == "__main__":
    unittest.main()


class VolatileQueryTests(unittest.TestCase):
    """odni.gov adds ?tmstv=<number> to every download link and changes it daily.

    Kept in the identity, the same four ODNI documents were flagged as new and
    downloaded again on most scans in December 2026 (owner, 2026-12-07: fix it).
    """

    ODNI = "https://www.odni.gov/download/13205/?tmstv=1796564300"

    def test_canonicalize_drops_tmstv(self) -> None:
        self.assertEqual(canonicalize_url(self.ODNI), "https://www.odni.gov/download/13205/")
        self.assertEqual(canonicalize_url(self.ODNI), canonicalize_url(self.ODNI.replace("1796564300", "1796227970")))

    def test_canonicalize_keeps_other_query_parameters(self) -> None:
        dcsa = "https://www.dcsa.mil/Portals/128/Documents/CTP/NAO/NSCAP-v2-4.pdf?ver=pdwWM3d9UV317iqbUyjM3Q%3d%3d"
        self.assertEqual(canonicalize_url(dcsa), dcsa)
        self.assertEqual(canonicalize_url("https://x.gov/d?id=7&tmstv=1&page=2"), "https://x.gov/d?id=7&page=2")

    def test_an_old_snapshot_key_with_tmstv_matches_the_new_identity(self) -> None:
        import json
        import tempfile
        from pathlib import Path

        from library_custodian.discovery import load_snapshot_documents

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "odni-icd-policies.json"
            path.write_text(json.dumps({"documents": {self.ODNI: {"last_modified": "Thu, 07 May 2026 19:09:47 GMT"}}}), encoding="utf-8")
            documents = load_snapshot_documents(path)
        self.assertEqual(list(documents), ["https://www.odni.gov/download/13205/"])
        self.assertEqual(documents["https://www.odni.gov/download/13205/"]["last_modified"], "Thu, 07 May 2026 19:09:47 GMT")


class ListedAddressTests(unittest.TestCase):
    """odni.gov answers a header check without tmstv with a web page and no file details.

    Seen on 2026-12-08, after the number was dropped from every address: the four
    ODNI files could not be checked for replacement in place. The number stays out
    of a document's identity and in the address requested (owner, 2026-12-08).
    """

    PAGE = "https://www.odni.gov/policy/"
    IDENTITY = "https://www.odni.gov/download/13205/"

    class OdniFetcher:
        number = "1"
        requested: list[str] = []

        def __init__(self, **_kwargs: object) -> None:
            pass

        def get(self, url: str, accept: str | None = None) -> tuple[bytes, dict[str, str]]:
            type(self).requested.append(url)
            if url == ListedAddressTests.PAGE:
                body = f'<a href="/download/13205/?tmstv={self.number}">ICD 712</a>'
                return body.encode(), {"content_type": "text/html", "final_url": url, "etag": "", "last_modified": "", "content_length": ""}
            return b"%PDF-1.7", self.head(url)

        def head(self, url: str) -> dict[str, str]:
            type(self).requested.append(url)
            listed = url.endswith(f"?tmstv={self.number}")
            return {"content_type": "application/pdf" if listed else "text/html", "etag": "v1" if listed else "",
                    "last_modified": "", "content_length": "", "final_url": ListedAddressTests.IDENTITY}

    def _scan(self, root: Path, number: str, **kwargs: object) -> dict:
        self.OdniFetcher.number = number
        self.OdniFetcher.requested = []
        registry = root / "registry.json"
        registry.write_text(json.dumps({"sources": [{
            "id": "odni", "url": self.PAGE, "allowed_domains": ["odni.gov"],
            "document_path_patterns": ["/download/"]}]}), encoding="utf-8")
        with mock.patch("library_custodian.discovery.Fetcher", self.OdniFetcher):
            return discover(None, registry, root / "state", root / "quarantine", **kwargs)

    def test_a_known_file_is_checked_at_the_listed_address(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._scan(root, "1")
            report = self._scan(root, "2")
            snapshot = json.loads((root / "state" / "snapshots" / "odni.json").read_text(encoding="utf-8"))
        self.assertIn(f"{self.IDENTITY}?tmstv=2", self.OdniFetcher.requested)
        self.assertNotIn(self.IDENTITY, self.OdniFetcher.requested)
        self.assertEqual(report["sources"][0]["unverified_documents"], [])
        self.assertEqual(report["sources"][0]["new_urls_since_previous_scan"], [])
        self.assertEqual(list(snapshot["documents"]), [self.IDENTITY])
        self.assertEqual(snapshot["documents"][self.IDENTITY]["etag"], "v1")
        self.assertEqual(report["sources"][0]["changed_since_previous_scan"], [])

    def test_a_download_uses_the_listed_address_and_records_the_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            report = self._scan(Path(temp), "3", download=True)
            [package] = Path(temp, "quarantine").rglob("*.intake.json")
            intake = json.loads(package.read_text(encoding="utf-8"))
        self.assertIn(f"{self.IDENTITY}?tmstv=3", self.OdniFetcher.requested)
        self.assertNotIn(self.IDENTITY, self.OdniFetcher.requested)
        self.assertEqual(intake["requested_source_uri"], self.IDENTITY)
        self.assertEqual(report["sources"][0]["verification_errors"], [])


class HostAliasTests(unittest.TestCase):
    """odni.gov linked its /download/<id>/ documents on site.cms.dni.gov for a morning.

    2026-12-22: the four ids were unchanged, but the scan read four new addresses,
    and that host answers robots.txt with 403, so nothing was requested and the
    source was incomplete. The owner's decision: the same documents as the
    www.odni.gov ones, requested there.
    """

    PAGE = "https://www.odni.gov/accountability/"
    IDENTITY = "https://www.odni.gov/download/13205/"
    CMS = "https://site.cms.dni.gov/download/13205/"

    def test_the_cms_host_download_is_the_www_document(self) -> None:
        self.assertEqual(canonicalize_url(self.CMS + "?tmstv=7"), self.IDENTITY)
        self.assertEqual(canonicalize_url(self.CMS + "?tmstv=7", keep_volatile=True), self.IDENTITY + "?tmstv=7")

    def test_other_paths_on_the_cms_host_are_left_alone(self) -> None:
        page = "https://site.cms.dni.gov/files/ICD-712.pdf"
        self.assertEqual(canonicalize_url(page), page)

    def test_a_snapshot_keyed_by_the_cms_host_matches_the_www_identity(self) -> None:
        from library_custodian.discovery import load_snapshot_documents

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "odni-icd-policies.json"
            path.write_text(json.dumps({"documents": {self.CMS: {"etag": None}}}), encoding="utf-8")
            self.assertEqual(list(load_snapshot_documents(path)), [self.IDENTITY])

    class OdniFetcher:
        host = "www.odni.gov"
        requested: list[str] = []

        def __init__(self, **_kwargs: object) -> None:
            pass

        def _refuse_cms(self, url: str) -> None:
            type(self).requested.append(url)
            if "site.cms.dni.gov" in url:
                raise PermissionError(f"could not read robots.txt (HTTP 403) for https://site.cms.dni.gov, so {url} was not requested")

        def get(self, url: str, accept: str | None = None) -> tuple[bytes, dict[str, str]]:
            self._refuse_cms(url)
            if url == HostAliasTests.PAGE:
                body = f'<a href="https://{self.host}/download/13205/?tmstv=1">ICD 712</a>'
                return body.encode(), {"content_type": "text/html", "final_url": url, "etag": "", "last_modified": "", "content_length": ""}
            return b"%PDF-1.7", self.head(url)

        def head(self, url: str) -> dict[str, str]:
            self._refuse_cms(url)
            return {"content_type": "application/pdf", "etag": "v1", "last_modified": "", "content_length": "",
                    "final_url": HostAliasTests.IDENTITY}

    def _scan(self, root: Path, host: str) -> dict:
        self.OdniFetcher.host = host
        self.OdniFetcher.requested = []
        registry = root / "registry.json"
        registry.write_text(json.dumps({"sources": [{
            "id": "odni", "url": self.PAGE, "allowed_domains": ["odni.gov", "dni.gov"],
            "document_path_patterns": ["^/download/\\d+/"]}]}), encoding="utf-8")
        with mock.patch("library_custodian.discovery.Fetcher", self.OdniFetcher):
            return discover(None, registry, root / "state", root / "quarantine")

    def test_a_scan_while_the_page_links_the_cms_host_reads_the_same_documents(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._scan(root, "www.odni.gov")
            report = self._scan(root, "site.cms.dni.gov")
            snapshot = json.loads((root / "state" / "snapshots" / "odni.json").read_text(encoding="utf-8"))
        source = report["sources"][0]
        self.assertEqual(source["new_urls_since_previous_scan"], [])
        self.assertEqual(source["verification_errors"], [])
        self.assertEqual(source["unverified_documents"], [])
        self.assertEqual(list(snapshot["documents"]), [self.IDENTITY])
        self.assertIn(self.IDENTITY + "?tmstv=1", self.OdniFetcher.requested)
        self.assertFalse([url for url in self.OdniFetcher.requested if "site.cms.dni.gov" in url])


class RootRelativeLinkTests(unittest.TestCase):
    """dcsa.mil linked a file as "Portals/161/..." without the leading slash.

    2026-12-22, CUI Resources page: DoD_CUI_ResourcesU_26-12-03.pdf resolved to
    the page's address with the path appended (a 404, in a browser too) while the
    file sat at the site root, so it was never taken in. A source may name the
    path starts that always sit at the root (owner, 2026-12-22).
    """

    PAGE = "https://www.dcsa.mil/Industrial-Security/CUI/CUI-Resources/"
    HTML = ('<a href="Portals/161/Documents/CTP/CUI/DoD_CUI_ResourcesU_26-12-03.pdf">DoD CUI Resources</a>'
            '<a href="/Portals/161/Documents/CTP/CUI/DCSA_CUI_101.pdf">CUI 101</a>'
            '<a href="Other-Page/">Other</a>')
    ROOT = "https://www.dcsa.mil/Portals/161/Documents/CTP/CUI/DoD_CUI_ResourcesU_26-12-03.pdf"

    def test_a_named_prefix_resolves_from_the_site_root(self) -> None:
        urls = [link["url"] for link in extract_links(self.HTML, self.PAGE, ["Portals/"])]
        self.assertEqual(urls, [self.ROOT, "https://www.dcsa.mil/Portals/161/Documents/CTP/CUI/DCSA_CUI_101.pdf",
                                self.PAGE + "Other-Page/"])

    def test_without_the_option_a_relative_link_stays_relative_to_the_page(self) -> None:
        urls = [link["url"] for link in extract_links(self.HTML, self.PAGE)]
        self.assertEqual(urls[0], self.PAGE + "Portals/161/Documents/CTP/CUI/DoD_CUI_ResourcesU_26-12-03.pdf")

    def test_a_scan_downloads_the_file_from_the_root_address(self) -> None:
        test = self

        class DcsaFetcher:
            def __init__(self, **_kwargs: object) -> None:
                pass

            def get(self, url: str, accept: str | None = None) -> tuple[bytes, dict[str, str]]:
                if url == test.PAGE:
                    return test.HTML.encode(), {"content_type": "text/html", "final_url": url, "etag": "", "last_modified": "", "content_length": ""}
                if url.startswith("https://www.dcsa.mil/Portals/"):
                    return b"%PDF-1.7", self.head(url)
                raise AssertionError(f"requested {url}")

            def head(self, url: str) -> dict[str, str]:
                if not url.startswith("https://www.dcsa.mil/Portals/"):
                    raise AssertionError(f"requested {url}")
                return {"content_type": "application/pdf", "etag": "", "last_modified": "Fri, 18 Dec 2026 20:08:13 GMT",
                        "content_length": "8", "final_url": url}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "registry.json"
            registry.write_text(json.dumps({"sources": [{
                "id": "cui", "url": self.PAGE, "allowed_domains": ["dcsa.mil"],
                "root_relative_prefixes": ["Portals/"]}]}), encoding="utf-8")
            with mock.patch("library_custodian.discovery.Fetcher", DcsaFetcher):
                report = discover(None, registry, root / "state", root / "quarantine", download=True)
            packages = [json.loads(path.read_text(encoding="utf-8")) for path in (root / "quarantine").rglob("*.intake.json")]
        self.assertEqual(report["sources"][0]["verification_errors"], [])
        self.assertIn(self.ROOT, [package["requested_source_uri"] for package in packages])

    def test_every_dcsa_listing_source_names_portals(self) -> None:
        registry = json.loads((Path(__file__).resolve().parents[1] / "config" / "source_registry.json").read_text(encoding="utf-8"))
        missing = [source["id"] for source in registry["sources"]
                   if source["id"].startswith("dcsa-") and str(source.get("url", "")).startswith("https://www.dcsa.mil/")
                   and source.get("root_relative_prefixes") != ["Portals/"]]
        self.assertEqual(missing, [])
