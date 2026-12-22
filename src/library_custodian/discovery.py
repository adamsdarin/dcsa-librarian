from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .audit import iter_jsonl
from .listings import (
    ecfr_latest_amendment,
    federal_register_documents,
    form_key,
    listing_fingerprint,
    parse_forms_table,
    parse_issuance_tables,
    parse_rss,
    scope_decision,
)


DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".json", ".xml"}


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[dict[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() == "a":
            values = dict(attrs)
            self._href = values.get("href")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() == "a" and self._href is not None:
            self.links.append({"href": self._href, "text": " ".join(self._text).strip()})
            self._href = None
            self._text = []


@dataclass
class WebItem:
    source_id: str
    url: str
    anchor_text: str
    inferred_filename: str
    status: str
    discovered_at: str
    authority_hint: str
    lifecycle_hint: str
    downloaded_path: str | None = None
    sha256: str | None = None
    bytes: int | None = None
    content_type: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    content_length: str | None = None
    change_signal: str = "unverified"
    changed_fields: list[str] | None = None
    intake_package_path: str | None = None
    resolved_url: str | None = None
    exclusion_reason: str | None = None
    # What a structured listing states about the document (listings.py): a
    # publisher's claim the Archivist checks against the document, never a finding.
    listing: dict[str, Any] | None = None
    listing_key: str | None = None


# listing_fingerprint changes when anything a structured listing states about a
# document changes (a DoD change number or date, a later eCFR amendment). It is
# absent for plain link sources, so it never makes their old snapshots "changed".
FINGERPRINT_FIELDS = ("sha256", "etag", "last_modified", "content_length", "listing_fingerprint")


def write_intake_package(destination: Path, item: WebItem, metadata: dict, source: dict[str, Any]) -> str:
    """Write the Archivist intake package beside a quarantined download.

    Content comes from build_intake_package, so the submission id is stable for
    identical bytes at the same resolved URL and required fields are checked
    before anything reaches the Archivist. Returns the submission id.
    """
    item.resolved_url = metadata.get("final_url") or item.url
    package = build_intake_package(item, source, "dcsa-librarian")
    package["source_filename"] = destination.name
    package["http_metadata"] = metadata
    if "redirect_chain" in metadata:
        package["redirect_chain"] = metadata["redirect_chain"]
    path = destination.with_name(destination.name + ".intake.json")
    path.write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")
    item.intake_package_path = str(path.resolve())
    return package["submission_id"]


def response_headers(response: Any) -> dict[str, str]:
    return {
        "content_type": response.headers.get_content_type(),
        "etag": (response.headers.get("ETag") or "").strip(),
        "last_modified": (response.headers.get("Last-Modified") or "").strip(),
        "content_length": (response.headers.get("Content-Length") or "").strip(),
        "final_url": canonicalize_url(response.geturl()),
    }


def compare_fingerprints(previous: dict[str, Any] | None, current: dict[str, Any]) -> tuple[str, list[str]]:
    """Classify a document against its previous snapshot record.

    A document is called changed only on positive evidence: a field present on
    both sides holds a different value. Absent evidence is reported as
    unverified, never as unchanged, so a silent gap cannot read as a clean scan.
    """
    if previous is None:
        return "new_to_snapshot", []
    before = {field: str(previous.get(field) or "") for field in FINGERPRINT_FIELDS}
    after = {field: str(current.get(field) or "") for field in FINGERPRINT_FIELDS}
    comparable = [field for field in FINGERPRINT_FIELDS if before[field] and after[field]]
    if not comparable:
        return "unverified", []
    differing = [field for field in comparable if before[field] != after[field]]
    return ("changed", differing) if differing else ("unchanged", [])


INTAKE_REQUIRED = (
    "submission_id",
    "producer_id",
    "retrieved_at",
    "requested_source_uri",
    "resolved_source_uri",
    "source_filename",
    "mime_type",
    "source_sha256",
    "source_bytes",
    "approval_state",
)


def build_intake_package(item: "WebItem", source: dict[str, Any], producer_id: str) -> dict[str, Any]:
    """Describe one quarantined download for handoff to the Archivist.

    Shaped to schemas/intake-package.schema.json. The submission id is derived
    from the resolved URL and the content hash, so re-downloading identical
    bytes from the same URL yields the same id and the Archivist can recognise
    a resubmission rather than treating it as a new document.

    `approval_state` is fixed: nothing this role produces is approved, and the
    package must not be able to claim otherwise.
    """
    resolved = item.resolved_url or item.url
    package = {
        "submission_id": hashlib.sha256(f"{resolved}\n{item.sha256}".encode()).hexdigest()[:32],
        "producer_id": producer_id,
        "retrieved_at": item.discovered_at,
        "requested_source_uri": item.url,
        "resolved_source_uri": resolved,
        "source_filename": item.inferred_filename,
        "mime_type": item.content_type or "application/octet-stream",
        "source_sha256": item.sha256,
        "source_bytes": item.bytes,
        "approval_state": "quarantined_unreviewed",
        "publisher_claim": item.anchor_text,
        "http_metadata": {
            "etag": item.etag,
            "last_modified": item.last_modified,
            "content_length": item.content_length,
            "content_type": item.content_type,
        },
        "producer_notes": (
            f"Discovered by source {item.source_id!r} with authority hint "
            f"{item.authority_hint!r}. Lifecycle and applicability are unverified: this package "
            "carries no evidence of currency, and the hint is a source property, not a finding."
        ),
    }
    proposed = source.get("proposed_collection")
    if proposed:
        package["proposed_collection"] = str(proposed)
    if item.listing:
        # the publisher's own row, for the Archivist to check against the document
        package["listing_row"] = dict(item.listing)
    # the registry source that found it, so the Archivist files it by rule, not by guess
    package["source_id"] = item.source_id

    missing = [field for field in INTAKE_REQUIRED if not package.get(field)]
    if missing:
        # better to fail here than to hand the Archivist an invalid package
        raise ValueError(f"intake package for {item.url} is missing required fields: {', '.join(missing)}")
    return package


def load_exclusions(path: Path | None) -> dict[str, dict[str, Any]]:
    """Documents deliberately kept out of the corpus, keyed by canonical URL.

    An exclusion is a recorded decision, not a filter: excluded documents are
    still seen, still snapshotted and still reported. Hiding them would make a
    scan look cleaner than the evidence warrants.
    """
    if path is None or not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    excluded: dict[str, dict[str, Any]] = {}
    for entry in data.get("exclusions", []):
        url = entry.get("url")
        if isinstance(url, str) and url:
            excluded[canonicalize_url(url)] = entry
    return excluded


def needs_review(item: "WebItem") -> bool:
    """A document is a review candidate when it is absent from the manifest or
    when the source's copy has changed since the last scan. A manifest hit is
    not on its own evidence that the held copy is still current.

    With no library to check against, manifest membership is unknown for every
    document, so only source-side movement counts. A run that merely established
    a source's first snapshot reports nothing: a baseline is not a finding.
    """
    if item.status == "excluded_from_scope":
        return False
    # Manifest membership means nothing for a detection-only record (an eCFR part
    # is not a library file), so, as with no library, only movement counts. A
    # document listed before its source was watched is counted, not reviewed,
    # until it changes (discover's watch_from_baseline).
    if item.status in {"manifest_not_checked", "detect_only", "listed_before_watch"}:
        return item.change_signal in {"changed", "new_to_snapshot"}
    return item.status != "known" or item.change_signal == "changed"


def load_snapshot_documents(snapshot_path: Path) -> dict[str, dict[str, Any]] | None:
    """Read a snapshot, or None when no usable baseline exists.

    None and {} are different answers: None means nothing to compare against,
    which is why an empty change list on a first scan must not read as "clean".
    """
    if not snapshot_path.is_file():
        return None
    try:
        data = json.loads(snapshot_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    # Keys go through canonicalize_url again, so a snapshot written before a
    # canonicalization rule changed (VOLATILE_QUERY_PARAMS) still matches the
    # documents a new scan reports, instead of reading as one removal and one
    # new document each.
    documents = data.get("documents")
    if isinstance(documents, dict):
        return {canonicalize_url(url): record for url, record in documents.items() if isinstance(record, dict)}
    urls = data.get("document_urls")
    if isinstance(urls, list):
        # schema 1 snapshots recorded URLs only: a URL baseline with no fingerprints
        return {canonicalize_url(url): {} for url in urls if isinstance(url, str)}
    return None


def make_run_dir(parent: Path, run_id: str) -> Path:
    """Create a fresh run directory, disambiguating runs inside the same second.

    Run ids are second-granular, so back-to-back scans would otherwise collide
    and abort the second one.
    """
    candidate = parent / run_id
    attempt = 1
    while candidate.exists():
        attempt += 1
        candidate = parent / f"{run_id}-{attempt}"
    candidate.mkdir(parents=True, exist_ok=False)
    return candidate


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# Characters that may stand unescaped in a path or query. "%" is listed safe so
# an already-encoded URL is left alone rather than double-encoded: "%20" must
# stay "%20" and not become "%2520".
URL_SAFE = "/%:@&=+$,;~-._!*'()"

# Query parameters that only defeat a cache and never name a different document.
# odni.gov adds ?tmstv=<number> to every /download/<id>/ link and changes the
# number several times a day; kept in the identity, it re-flagged and
# re-downloaded the same four ODNI documents on most scans (owner, 2026-12-07:
# "fix the errors with the pipeline so it doesn't get stopped again"). The file is
# the same with or without it (ICD 712 checked byte for byte, 2026-12-07). A
# header check is not the same: without the number odni.gov answers a HEAD with a
# web page and no file details, so a listing's links are still requested as listed
# (extract_links "request_url"; owner, 2026-12-08).
VOLATILE_QUERY_PARAMS = frozenset({"tmstv"})


# A second host that serves the same documents as the one a source is keyed
# by: host -> (the host the documents are keyed and requested under, the paths
# this holds for). On 2026-12-22 odni.gov/accountability/ linked its four
# /download/<id>/ documents on site.cms.dni.gov for a morning and then went
# back to www.odni.gov. The ids were unchanged, but the scan read four new
# addresses, and site.cms.dni.gov answers robots.txt with 403, so nothing could
# be requested there (owner, 2026-12-22: treat them as the same documents).
# They are requested on www.odni.gov, whose robots.txt can be read; the robots
# rule itself is unchanged.
HOST_ALIASES = {"site.cms.dni.gov": ("www.odni.gov", re.compile(r"^/download/\d+/"))}


def _without_volatile_params(query: str) -> str:
    return "&".join(part for part in query.split("&")
                    if part and part.split("=", 1)[0].casefold() not in VOLATILE_QUERY_PARAMS)


def canonicalize_url(url: str, keep_volatile: bool = False) -> str:
    """One spelling per document. ``keep_volatile`` leaves VOLATILE_QUERY_PARAMS in,
    for the address to request rather than the document's identity."""
    parts = urllib.parse.urlsplit(url)
    scheme = parts.scheme.casefold()
    hostname = (parts.hostname or "").casefold()
    port = f":{parts.port}" if parts.port and parts.port not in {80, 443} else ""
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    # DCSA publishes filenames containing spaces, and urllib refuses to request
    # a URL with a raw space. Unencoded, such a document could be discovered but
    # never probed for revision and never downloaded — the failure would land on
    # exactly the documents that matter, including every VOI newsletter.
    # Encoding here also collapses the encoded and unencoded spellings of one
    # document into a single identity.
    path = urllib.parse.quote(path, safe=URL_SAFE)
    alias = HOST_ALIASES.get(hostname)
    if alias and alias[1].match(path):
        hostname = alias[0]
    query = parts.query if keep_volatile else _without_volatile_params(parts.query)
    query = urllib.parse.quote(query, safe=URL_SAFE + "?")
    return urllib.parse.urlunsplit((scheme, hostname + port, path, query, ""))


def domain_allowed(url: str, allowed_domains: list[str]) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").casefold()
    return any(host == domain.casefold() or host.endswith("." + domain.casefold()) for domain in allowed_domains)


def infer_filename(url: str, anchor_text: str) -> str:
    anchor = anchor_text.strip().replace("\u200b", "")
    anchor_name = Path(anchor).name
    if Path(anchor_name).suffix.casefold() in DOCUMENT_EXTENSIONS:
        return anchor_name
    url_name = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).name
    return url_name or "unnamed-document"


def is_document_link(url: str, anchor_text: str, patterns: list[str] | None = None) -> bool:
    """A link to a document rather than a page.

    ``patterns`` are a source's own path patterns for documents served without a
    file extension: ODNI serves its directives as /download/<id>/, and OPM's
    CHCO memos are pages under /chcoc/latest-memos/.
    """
    path = urllib.parse.urlsplit(url).path
    names = (Path(path).suffix.casefold(), Path(anchor_text.strip()).suffix.casefold())
    if any(name in DOCUMENT_EXTENSIONS for name in names) or "/fileid/" in path.casefold():
        return True
    return any(re.search(pattern, path, re.IGNORECASE) for pattern in patterns or [])


def quarantine_filename(filename: str, metadata: dict[str, Any]) -> str:
    """The name a download is stored under, with a real extension.

    A document served from an address without one (/download/13208/) would land
    in quarantine with no extension. The name the server redirected to is used
    when it has one, then the response's content type; a name that already has a
    document extension is kept as it is.
    """
    if Path(filename).suffix.casefold() in DOCUMENT_EXTENSIONS | {".html", ".htm"}:
        return filename
    final = Path(urllib.parse.unquote(urllib.parse.urlsplit(metadata.get("final_url") or "").path)).name
    if Path(final).suffix.casefold() in DOCUMENT_EXTENSIONS:
        return final
    extension = mimetypes.guess_extension(metadata.get("content_type") or "") or ""
    return filename + (".html" if extension in {".htm", ".html"} else extension)


def extract_links(html: str, base_url: str, root_relative_prefixes: list[str] | None = None) -> list[dict[str, str]]:
    """The links on a page, as absolute addresses.

    ``root_relative_prefixes`` is a source's own list of path starts that always
    sit at the site root. dcsa.mil keeps every file under /Portals/, and on
    2026-12-22 its CUI Resources page linked one as "Portals/161/..." without the
    leading slash, which resolves (in a browser too) to the page's address with
    the path appended, a 404; the file was at the root (owner, 2026-12-22).
    """
    parser = LinkParser()
    parser.feed(html)
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    prefixes = tuple(prefix.casefold() for prefix in root_relative_prefixes or [])
    for item in parser.links:
        href = item["href"].strip()
        if prefixes and href.casefold().startswith(prefixes):
            href = "/" + href
        joined = urllib.parse.urljoin(base_url, href)
        absolute = canonicalize_url(joined)
        if absolute in seen:
            continue
        seen.add(absolute)
        link = {"url": absolute, "text": item["text"]}
        listed = canonicalize_url(joined, keep_volatile=True)
        if listed != absolute:
            link["request_url"] = listed
        results.append(link)
    return results


class Fetcher:
    def __init__(self, user_agent: str, timeout: float, max_bytes: int, delay_seconds: float, respect_robots: bool = True) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.delay_seconds = delay_seconds
        self.respect_robots = respect_robots
        self._robots: dict[str, tuple[urllib.robotparser.RobotFileParser | None, str]] = {}
        self._last_request = 0.0

    def _load_robots(self, origin: str) -> tuple[urllib.robotparser.RobotFileParser | None, str]:
        """Fetch and parse robots.txt under this crawler's own declared identity.

        RobotFileParser.read() issues its own request as Python-urllib, not as
        the user agent this crawler declares for every other request. A site
        that rejects that default then yields 403, which the parser records as
        "disallow everything" — a refusal indistinguishable from a real policy.
        Asking under the identity we actually crawl with is the consistent
        thing to do, and it keeps a transport failure from being reported as a
        policy decision.
        """
        parser = urllib.robotparser.RobotFileParser()
        url = origin + "/robots.txt"
        parser.set_url(url)
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": "text/plain,*/*"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                text = response.read(self.max_bytes).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                # no policy published is not the same as a policy of silence
                parser.parse([])
                return parser, f"no robots.txt (HTTP {exc.code})"
            return None, f"could not read robots.txt (HTTP {exc.code})"
        except Exception as exc:
            return None, f"could not read robots.txt ({type(exc).__name__}: {exc})"
        parser.parse(text.splitlines())
        return parser, "ok"

    def _check_allowed(self, url: str) -> None:
        """Raise PermissionError unless robots policy permits this URL.

        The message distinguishes a policy that forbids the path from a policy
        that could not be retrieved. They call for different responses, and
        collapsing them hides which one happened.
        """
        if not self.respect_robots:
            return
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(origin)
        parser, status = self._robots[origin]
        if parser is None:
            raise PermissionError(
                f"{status} for {origin}, so its crawling policy is unknown and {url} was not requested"
            )
        if not parser.can_fetch(self.user_agent, url):
            raise PermissionError(f"robots.txt at {origin} disallows {url} for {self.user_agent}")

    def _throttle(self) -> None:
        wait = self.delay_seconds - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)

    def head(self, url: str) -> dict[str, str]:
        """Freshness probe for a document already held in the manifest.

        Headers only: a revision check must not cost a full re-download of every
        known document on every scan.
        """
        self._check_allowed(url)
        self._throttle()
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": self.user_agent, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response_headers(response)
        finally:
            self._last_request = time.monotonic()

    def get(self, url: str, accept: str | None = None) -> tuple[bytes, dict[str, str]]:
        self._check_allowed(url)
        self._throttle()
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": accept or "text/html,application/pdf,application/octet-stream;q=0.8"})
        redirect_chain = []
        fetcher = self
        class CaptureRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                if not domain_allowed(newurl, getattr(fetcher, "allowed_domains", [urllib.parse.urlsplit(url).hostname])):
                    raise PermissionError(f"redirect outside official-source allowlist: {newurl}")
                fetcher._check_allowed(newurl)
                redirect_chain.append(newurl)
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        with urllib.request.build_opener(CaptureRedirect()).open(request, timeout=self.timeout) as response:
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > self.max_bytes:
                raise ValueError(f"response exceeds {self.max_bytes} bytes")
            data = response.read(self.max_bytes + 1)
            if len(data) > self.max_bytes:
                raise ValueError(f"response exceeds {self.max_bytes} bytes")
            metadata = response_headers(response)
            metadata["redirect_chain"] = redirect_chain
        self._last_request = time.monotonic()
        return data, metadata


URL_FIELDS = ("canonical_source_uri", "canonical_source_url", "source_url", "source_uri")
# Where the Archivist writes the published records with its reviewed decisions
# applied (the same relative path it uses). A byte-verified official URL it
# records by decision is written there only; documents.jsonl keeps each record
# as it was ingested.
ENRICHED_MANIFEST = "ROBOT_READABLE_DIRECTORY/MANIFESTS/DOCUMENTS_ENRICHED.jsonl"


def record_urls(record: dict[str, Any]) -> list[str]:
    """The official URLs a manifest record carries."""
    return [record[field] for field in URL_FIELDS if isinstance(record.get(field), str) and record[field].startswith("http")]


def load_recorded_urls(library_root: Path) -> dict[str, list[str]]:
    """Official URLs recorded in the enriched manifest, by document_id.

    A URL the Archivist recorded there (a reviewed decision, byte-verified)
    is the document's official source as much as one in documents.jsonl.
    Without this, the DoD CUI Program's copy of SF 901, whose dodcui.mil
    address is recorded only there, stayed "unsourced", and every scan
    compared DCSA's plain SF 901 of the same file name with it (bytes_differ,
    2026-10-01 to 2026-12-15). A library with no enriched manifest has none.
    """
    path = library_root / ENRICHED_MANIFEST
    recorded: dict[str, list[str]] = {}
    if path.is_file():
        for _, record in iter_jsonl(path):
            urls = record_urls(record)
            if urls and record.get("document_id"):
                recorded.setdefault(str(record["document_id"]), []).extend(urls)
    return recorded


def load_known_documents(library_root: Path) -> tuple[set[str], set[str]]:
    entry = json.loads((library_root / "START_HERE_FOR_ROBOTS.json").read_text(encoding="utf-8-sig"))
    manifest = library_root / entry["documents"]
    filenames: set[str] = set()
    urls: set[str] = set()
    for _, record in iter_jsonl(manifest):
        for field in ("human_source_path", "original_source_path"):
            value = record.get(field)
            if isinstance(value, str) and value:
                filenames.add(Path(value).name.casefold())
        urls.update(canonicalize_url(value) for value in record_urls(record))
    for recorded in load_recorded_urls(library_root).values():
        urls.update(canonicalize_url(value) for value in recorded)
    return filenames, urls


def load_unsourced_documents(library_root: Path) -> dict[str, list[dict[str, str]]]:
    """Library records with retained bytes but no official URL, keyed by filename.

    These cannot be rebuilt from an official source. A scan that meets a
    document of the same name can close that gap, but only by an exact byte
    match against the retained file; a matching name alone proves nothing.

    A record is keyed by its retained file's name and, when the library renamed
    the file, by its `original_source_path` name too: `load_known_documents`
    counts both names as known, so a link that matches only the original name
    must still get the byte check (DCSA's 'sf-328 (Aug 2026).pdf', held as
    'SF 328 Aug 2026.pdf', was called known unchecked on 2026-12-15).

    A URL recorded in the enriched manifest (`load_recorded_urls`) counts as
    one on record: that record is sourced and is not compared by name.
    """
    entry = json.loads((library_root / "START_HERE_FOR_ROBOTS.json").read_text(encoding="utf-8-sig"))
    recorded = load_recorded_urls(library_root)
    unsourced: dict[str, list[dict[str, str]]] = {}
    for _, record in iter_jsonl(library_root / entry["documents"]):
        if record_urls(record) or str(record.get("document_id")) in recorded:
            continue
        path = record.get("human_source_path")
        if isinstance(path, str) and path and (library_root / path).is_file():
            names = {Path(path).name.casefold()}
            original = record.get("original_source_path")
            if isinstance(original, str) and original:
                names.add(Path(original).name.casefold())
            for name in sorted(names):
                unsourced.setdefault(name, []).append(
                    {"document_id": str(record["document_id"]), "human_source_path": path})
    return unsourced


def load_verified_provenance(state_dir: Path) -> set[tuple[str, str]]:
    """(document_id, requested URL) pairs an earlier scan found byte-identical.

    The provenance check downloads the whole file, so it is made once per
    document and address: after a `verified` row the document is probed by its
    headers like any other known document, and a later change still shows as a
    changed fingerprint. A `bytes_differ` row is not skipped; it is re-checked
    and reported on every scan until it is reviewed.
    """
    ledger = state_dir / "provenance" / "provenance.jsonl"
    verified: set[tuple[str, str]] = set()
    if not ledger.is_file():
        return verified
    for line in ledger.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("status") == "verified" and row.get("document_id") and row.get("requested_url"):
            verified.add((str(row["document_id"]), str(row["requested_url"])))
    return verified


def verify_provenance(library_root: Path, candidates: list[dict[str, str]], item: "WebItem",
                      data: bytes, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare downloaded bytes with each same-named retained file."""
    digest = hashlib.sha256(data).hexdigest()
    rows = []
    for candidate in candidates:
        retained = hashlib.sha256((library_root / candidate["human_source_path"]).read_bytes()).hexdigest()
        rows.append({
            "document_id": candidate["document_id"],
            "source_id": item.source_id,
            "requested_url": item.url,
            "resolved_url": metadata.get("final_url") or item.url,
            "source_sha256": digest,
            "retained_sha256": retained,
            "status": "verified" if digest == retained else "bytes_differ",
            "checked_utc": utc_now(),
        })
    return rows


SOURCE_KINDS = ("links", "issuance_table", "rss", "federal_register", "ecfr_versions", "forms_table")


def resolve_scopes(source: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    """A copy of a source whose named scopes ("scope": "dod-security") are filled
    in from the registry's top-level `scopes`, so several sources share one list.
    A scope's own ``exclude_scope`` names another scope the same way; it is filled
    in on a copy, so the registry is never changed."""
    scopes = registry.get("scopes") or {}

    def lookup(value: Any) -> Any:
        if isinstance(value, str):
            if value not in scopes:
                raise KeyError(f"source {source.get('id')!r} names scope {value!r}, which the registry does not define")
            value = scopes[value]
        if isinstance(value, dict) and isinstance(value.get("exclude_scope"), str):
            other = value["exclude_scope"]
            if other not in scopes:
                raise KeyError(f"source {source.get('id')!r} excludes scope {other!r}, which the registry does not define")
            value = {**value, "exclude_scope": scopes[other]}
        return value

    resolved = dict(source)
    if "scope" in resolved:
        resolved["scope"] = lookup(resolved["scope"])
    if resolved.get("queries"):
        resolved["queries"] = [{**query, "scope": lookup(query["scope"])} if "scope" in query else query for query in resolved["queries"]]
    return resolved


def _crawl_source(source: dict[str, Any], fetcher: Fetcher, stats: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every document a source lists, and the pages read to find them.

    ``kind`` (default "links") selects how the source is read; the structured
    kinds are in listings.py. A source's ``scope`` keeps only the documents it
    covers: the rest are counted in ``stats`` and never downloaded or
    snapshotted (Policy Watch requirement R1).
    """
    kind = source.get("kind", "links")
    stats = stats if stats is not None else {}
    stats.update({"kind": kind, "out_of_scope": 0, "out_of_scope_examples": [], "items_without_document": []})
    if kind == "links":
        documents, pages = _crawl_links(source, fetcher)
    elif kind == "issuance_table":
        documents, pages = _crawl_issuance_tables(source, fetcher)
    elif kind == "rss":
        # filtered on each item's title and summary before its page is requested
        return _crawl_rss(source, fetcher, stats)
    elif kind == "federal_register":
        # filtered per query: a rule amending a watched CFR part needs no filter
        return _crawl_federal_register(source, fetcher, stats)
    elif kind == "ecfr_versions":
        documents, pages = _crawl_ecfr_versions(source, fetcher)
    elif kind == "forms_table":
        # filtered on the form number before any form's own page is requested
        return _crawl_forms_table(source, fetcher, stats)
    else:
        raise ValueError(f"source {source.get('id')!r} has unknown kind {kind!r}; known kinds: {', '.join(SOURCE_KINDS)}")
    return _in_scope(source.get("scope"), documents, stats), pages


def _in_scope(scope: dict[str, Any] | None, documents: list[dict[str, Any]], stats: dict[str, Any]) -> list[dict[str, Any]]:
    if not scope:
        return documents
    kept = []
    for document in documents:
        if scope_decision(scope, document.get("scope_text") or document.get("text", ""), document.get("number"), document.get("form"),
                          url=document.get("url")):
            _count_out_of_scope(stats, document.get("text", ""))
            continue
        kept.append(document)
    return kept


def _count_out_of_scope(stats: dict[str, Any], text: str) -> None:
    stats["out_of_scope"] += 1
    if len(stats["out_of_scope_examples"]) < 5:
        stats["out_of_scope_examples"].append(text[:120])


def _page_record(url: str, data: bytes, metadata: dict[str, Any]) -> dict[str, Any]:
    return {"url": url, **metadata, "sha256": hashlib.sha256(data).hexdigest()}


def _official(url: str, source: dict[str, Any]) -> bool:
    return urllib.parse.urlsplit(url).scheme == "https" and domain_allowed(url, source["allowed_domains"])


def _crawl_issuance_tables(source: dict[str, Any], fetcher: Fetcher) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The DoD Directives Division's listing tables: one document per issuance row."""
    documents: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for page_url in [canonicalize_url(url) for url in source.get("urls") or [source["url"]]]:
        data, metadata = fetcher.get(page_url)
        pages.append(_page_record(page_url, data, metadata))
        rows = parse_issuance_tables(data.decode("utf-8", errors="replace"), metadata.get("final_url") or page_url, source.get("issuance_type"))
        if not rows:
            # a listing page that parses to nothing has changed shape; never read that as "no issuances"
            raise ValueError(f"{page_url} has no issuance table this parser can read")
        for row in rows:
            row["url"] = canonicalize_url(row["url"])
            row["listing"]["url"] = row["url"]
            if _official(row["url"], source) and row["url"] not in seen:
                seen.add(row["url"])
                documents.append(row)
    return documents, pages


def _crawl_rss(source: dict[str, Any], fetcher: Fetcher, stats: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """A feed whose items are report pages; each page's own PDF is the document.

    The scope filter runs on the feed's title and summary before any report page
    is requested (requirement R6), so an off-topic item costs nothing.
    """
    feed_url = canonicalize_url(source["url"])
    data, metadata = fetcher.get(feed_url, accept="application/rss+xml, application/xml;q=0.9, */*;q=0.1")
    pages = [_page_record(feed_url, data, metadata)]
    pattern = source.get("document_pattern")
    documents: list[dict[str, Any]] = []
    for item in parse_rss(data):
        text = f"{item['title']} {item['description']}"
        if scope_decision(source.get("scope"), text):
            stats["out_of_scope"] += 1
            if len(stats["out_of_scope_examples"]) < 5:
                stats["out_of_scope_examples"].append(item["title"][:120])
            continue
        page_url = canonicalize_url(item["link"])
        if not _official(page_url, source):
            stats["items_without_document"].append({"url": page_url, "reason": "item link outside the source's official domains"})
            continue
        page, page_meta = fetcher.get(page_url)
        pages.append(_page_record(page_url, page, page_meta))
        links = extract_links(page.decode("utf-8", errors="replace"), page_meta.get("final_url") or page_url)
        candidates = [link for link in links if _official(link["url"], source) and is_document_link(link["url"], link["text"])
                      and (not pattern or re.search(pattern, urllib.parse.urlsplit(link["url"]).path, re.IGNORECASE))]
        if not candidates:
            stats["items_without_document"].append({"url": page_url, "reason": "no document link on the item's page matched"})
            continue
        listing = {"title": item["title"], "published": item["published"], "page": page_url,
                   "summary": item["description"][:600], "url": candidates[0]["url"]}
        documents.append({"url": candidates[0]["url"], "text": item["title"], "listing_key": item["guid"], "listing": listing})
    return documents, pages


def _crawl_federal_register(source: dict[str, Any], fetcher: Fetcher, stats: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Federal Register API searches; each result's official PDF is the document.

    Each query carries its own scope: a search for rules amending 32 CFR Part 117
    is in scope by construction, a phrase search is not and is filtered.
    """
    documents: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for query in source.get("queries") or []:
        url = canonicalize_url(query["url"])
        data, metadata = fetcher.get(url, accept="application/json")
        pages.append(_page_record(url, data, metadata))
        payload = json.loads(data.decode("utf-8"))
        if "results" not in payload and payload.get("count") != 0:
            raise ValueError(f"{url} did not answer with Federal Register results: {str(payload)[:200]}")
        found = federal_register_documents(payload)
        for document in _in_scope(query.get("scope"), found, stats):
            document["url"] = canonicalize_url(document["url"])
            document["listing"]["query"] = query.get("label", url)
            # A phrase or agency search finds notices that only mention a subject:
            # what it keeps is read in full and kept, discarded or held (R6-R11).
            document["listing"]["triage"] = bool(query.get("triage"))
            if _official(document["url"], source) and document["listing_key"] not in seen:
                seen.add(document["listing_key"])
                documents.append(document)
    return documents, pages


def _crawl_ecfr_versions(source: dict[str, Any], fetcher: Fetcher) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The newest amendment date of each watched CFR part, subpart or section, from
    the eCFR versioner API.

    Detection only: eCFR's robots.txt disallows its full-text API, so the text of
    an amendment is acquired from the Federal Register source (the final rule)
    rather than from eCFR. One stable record per unit; a later amendment date
    changes its listing fingerprint and marks it changed. A whole part suits a
    part such as 32 CFR 117; a subpart or a single section suits a unit inside a
    part that changes for other reasons all the time, such as one clause of FAR
    Part 52 ("subparts": ["4.4"], "sections": ["52.204-21"]).
    """
    title = int(source["title"])
    documents: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    watched = [("part", str(p)) for p in source.get("parts") or []]
    watched += [("subpart", str(s)) for s in source.get("subparts") or []]
    watched += [("section", str(s)) for s in source.get("sections") or []]
    for level, unit in watched:
        url = canonicalize_url(f"https://www.ecfr.gov/api/versioner/v1/versions/title-{title}.json?{level}={unit}")
        data, metadata = fetcher.get(url, accept="application/json")
        pages.append(_page_record(url, data, metadata))
        payload = json.loads(data.decode("utf-8"))
        # "32 CFR Part 117", "48 CFR Subpart 4.4", "48 CFR 52.204-21"
        citation = f"{title} CFR " + {"part": f"Part {unit}", "subpart": f"Subpart {unit}", "section": unit}[level]
        latest = ecfr_latest_amendment(payload)
        if not latest:
            raise ValueError(f"{url} reported no amendment dates for {citation}")
        reader_url = canonicalize_url(f"https://www.ecfr.gov/current/title-{title}/{level}-{unit}")
        listing = {"citation": citation, "latest_amendment_date": latest,
                   "section_versions": len(payload.get("content_versions") or []), "url": reader_url}
        # A part keeps the key it has always had, so existing snapshots still match.
        key = f"{title} CFR {unit}" if level != "subpart" else f"{title} CFR Subpart {unit}"
        documents.append({"url": reader_url, "text": citation, "listing_key": key, "listing": listing})
    return documents, pages


def _crawl_forms_table(source: dict[str, Any], fetcher: Fetcher, stats: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """A forms listing (WHS DD forms, GSA forms library, OPM standard forms): one
    document per watched form.

    The scope, a watchlist of form numbers, is applied to the listing before any
    form's own page is requested, so a form outside the watchlist costs nothing.
    A row that links the form's file (OPM) needs no second request. A row that
    links a page about the form (WHS, GSA) has that page read for the file: a
    link matching the source's `document_pattern`, preferring one whose text is
    the form number (the DD 254 page also links its instructions). A form whose
    page offers no file (a controlled DD form, an SF ordered through GSA Global
    Supply) is still watched through its listing row, detection only: its page
    is its address, and nothing is downloaded or probed.
    """
    pattern = source.get("document_pattern")
    documents: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for listing_url in [canonicalize_url(url) for url in source.get("urls") or [source["url"]]]:
        data, metadata = fetcher.get(listing_url)
        pages.append(_page_record(listing_url, data, metadata))
        rows = parse_forms_table(data.decode("utf-8", errors="replace"), metadata.get("final_url") or listing_url)
        if not rows:
            # a listing page that parses to nothing has changed shape; never read that as "no forms"
            raise ValueError(f"{listing_url} has no forms table this parser can read")
        for row in rows:
            if scope_decision(source.get("scope"), row["text"], form=row["form"]):
                _count_out_of_scope(stats, row["text"])
                continue
            if row["listing_key"] in seen:
                continue
            seen.add(row["listing_key"])
            link = canonicalize_url(row["link"])
            listing = row["listing"]
            if not _official(link, source):
                stats["items_without_document"].append({"url": link, "reason": f"{row['form']} links outside the source's official domains"})
                continue
            if is_document_link(link, ""):
                listing.update({"page": None, "url": link})
            else:
                page, page_meta = fetcher.get(link)
                pages.append(_page_record(link, page, page_meta))
                files = [found for found in extract_links(page.decode("utf-8", errors="replace"), page_meta.get("final_url") or link)
                         if _official(found["url"], source) and is_document_link(found["url"], found["text"])
                         and (not pattern or re.search(pattern, urllib.parse.urlsplit(found["url"]).path, re.IGNORECASE))]
                named = [found for found in files if form_key(found["text"]) == row["form"]]
                chosen = (named or files or [None])[0]
                listing.update({"page": link, "url": chosen["url"] if chosen else None})
            document = {"url": listing["url"] or link, "text": row["text"], "form": row["form"],
                        "listing_key": row["listing_key"], "listing": listing}
            if not listing["url"]:
                document["acquire"] = False
            documents.append(document)
    return documents, pages


def _crawl_links(source: dict[str, Any], fetcher: Fetcher) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    start = canonicalize_url(source["url"])
    patterns = source.get("document_path_patterns")
    allowed_domains = source["allowed_domains"]
    max_depth = int(source.get("max_depth", 0))
    max_pages = int(source.get("max_pages", 25))
    prefix = source.get("crawl_path_prefix")
    queue: deque[tuple[str, int]] = deque([(start, 0)])
    visited: set[str] = set()
    documents: list[dict[str, str]] = []
    # Links are deduplicated within a page by extract_links, but a document
    # linked from several pages of the same section would otherwise be recorded
    # once per page: inflating counts, probing it repeatedly, and listing it
    # more than once for review.
    seen_documents: set[str] = set()
    pages: list[dict[str, str]] = []

    while queue and len(visited) < max_pages:
        page_url, depth = queue.popleft()
        if page_url in visited:
            continue
        visited.add(page_url)
        data, metadata = fetcher.get(page_url)
        pages.append({"url": page_url, **metadata, "sha256": hashlib.sha256(data).hexdigest()})
        if "html" not in metadata.get("content_type", ""):
            continue
        links = extract_links(data.decode("utf-8", errors="replace"), metadata.get("final_url") or page_url,
                              source.get("root_relative_prefixes"))
        for link in links:
            url = link["url"]
            if urllib.parse.urlsplit(url).scheme != "https" or not domain_allowed(url, allowed_domains):
                continue
            if is_document_link(url, link["text"], patterns):
                if url not in seen_documents:
                    seen_documents.add(url)
                    documents.append(link)
                continue
            path = urllib.parse.urlsplit(url).path
            if depth < max_depth and (not prefix or path.casefold().startswith(str(prefix).casefold())):
                queue.append((url, depth + 1))
    return documents, pages


def discover(
    library_root: Path | None,
    registry_path: Path,
    state_dir: Path,
    quarantine_dir: Path,
    selected_sources: set[str] | None = None,
    download: bool = False,
    verify_known: bool = True,
    exclusions_path: Path | None = None,
    download_match: str | None = None,
    backfill: bool = False,
) -> dict[str, Any]:
    """Scan the selected sources.

    `download_match` narrows what `download` fetches to documents whose URL,
    link text or filename contains it (case-insensitive). Everything else on
    the page is still seen, classified and reported as a candidate: the filter
    limits what lands in quarantine, never what the scan reports.

    A source marked `watch_from_baseline` reports and downloads only documents
    that appear or change after its first scan; what it already listed then is
    counted as `listed_before_watch`, not offered for review. `backfill` treats
    those as missing from the manifest instead, for a deliberate catch-up run.
    """
    wanted = (download_match or "").casefold()
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    registry["sources"] = [resolve_scopes(source, registry) for source in registry.get("sources", [])]
    settings = registry.get("settings", {})
    fetcher = Fetcher(
        user_agent=settings.get("user_agent", "DCSA-Library-Custodian/0.1 (+local-governance-audit)"),
        timeout=float(settings.get("timeout_seconds", 20)),
        max_bytes=int(settings.get("max_response_bytes", 104857600)),
        delay_seconds=float(settings.get("delay_seconds", 0.5)),
        respect_robots=bool(settings.get("respect_robots", True)),
    )
    # Without a library the scan still detects source-side movement; it just
    # cannot say whether the corpus already holds what it finds.
    known_filenames, known_urls = load_known_documents(library_root) if library_root is not None else (set(), set())
    unsourced = load_unsourced_documents(library_root) if library_root is not None and download else {}
    verified_before = load_verified_provenance(state_dir) if unsourced else set()
    provenance: list[dict[str, Any]] = []
    exclusions = load_exclusions(exclusions_path)
    run_dir = make_run_dir(state_dir / "scans", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    run_id = run_dir.name
    quarantine_run = quarantine_dir / run_id
    now = utc_now()
    items: list[WebItem] = []
    sources_report: list[dict[str, Any]] = []
    browser_only: list[dict[str, Any]] = []

    for source in registry.get("sources", []):
        source_id = source["id"]
        if not source.get("enabled", True) or (selected_sources and source_id not in selected_sources):
            continue
        if source.get("browser_only"):
            # The listing is built in the browser, so a direct scan would see no
            # documents and read as clean forever. It is listed as not scanned,
            # never as "ok", and is reached through browser-import instead.
            browser_only.append({"source_id": source_id, "url": source.get("url"),
                                 "note": "browser capture required: see references/discovery.md, Browser fallback"})
            continue
        try:
            fetcher.allowed_domains = source.get("allowed_domains", [urllib.parse.urlsplit(source["url"]).hostname])
            crawl_stats: dict[str, Any] = {}
            documents, pages = _crawl_source(source, fetcher, crawl_stats)
            # Some sources publish immutable records. Probing those for in-place
            # revision is cost with no possible finding, so the registry can opt
            # a source out; the global flag can only ever narrow it further.
            # A detection-only source ("acquire": false) is never fetched beyond its
            # listing: eCFR's robots.txt disallows the text its listing points at.
            source_acquire = bool(source.get("acquire", True))
            source_verify = verify_known and bool(source.get("verify_known", True)) and source_acquire
            source_items: list[WebItem] = []
            snapshot_path = state_dir / "snapshots" / f"{source_id}.json"
            previous_documents = load_snapshot_documents(snapshot_path)
            # A listed document keeps its listing key when its address changes (a DoD
            # PDF's ?ver= token changes on every revision), so the previous record is
            # found by key as well as by address.
            previous_by_key = {record["listing_key"]: record for record in (previous_documents or {}).values() if record.get("listing_key")}
            current_documents: dict[str, dict[str, Any]] = {}
            verification_errors: list[dict[str, str]] = []
            changed: list[dict[str, Any]] = []
            intake_packages: list[str] = []
            for link in documents:
                filename = infer_filename(link["url"], link["text"])
                # what is asked for; item.url stays the document's identity
                request_url = link.get("request_url") or link["url"]
                # the file's bytes and headers, when a header check had to download it
                probed: tuple[bytes, dict[str, str]] | None = None
                fetch_failed = False
                exclusion = exclusions.get(link["url"])
                # first seen on a watch_from_baseline source since its first scan
                appeared = False
                if exclusion is not None:
                    status = "excluded_from_scope"
                elif not source_acquire or link.get("acquire") is False:
                    # a whole source (eCFR), or one listed document with no file to
                    # fetch (a controlled DD form): watched through its listing only
                    status = "detect_only"
                elif library_root is None:
                    status = "manifest_not_checked"
                elif link["url"] in known_urls or filename.casefold() in known_filenames:
                    status = "known"
                else:
                    status = "missing_from_manifest"
                if status == "missing_from_manifest" and source.get("watch_from_baseline") and not backfill:
                    # Only what appears or changes after the first scan is news. A
                    # first scan would otherwise quarantine every listed document
                    # the library lacks: a back-fill nobody asked for.
                    prior = (previous_documents or {}).get(link["url"])
                    if prior is None and link.get("listing_key"):
                        prior = previous_by_key.get(link["listing_key"])
                    appeared = previous_documents is not None and prior is None
                    relisted = prior is not None and bool(prior.get("listing_fingerprint")) and \
                        prior.get("listing_fingerprint") != listing_fingerprint(link.get("listing"))
                    if not (appeared or relisted):
                        status = "listed_before_watch"
                item = WebItem(
                    source_id=source_id,
                    url=link["url"],
                    anchor_text=link["text"],
                    inferred_filename=filename,
                    status=status,
                    discovered_at=now,
                    authority_hint=source.get("authority_hint", "unreviewed_official_source"),
                    lifecycle_hint="unverified",
                    exclusion_reason=(exclusion or {}).get("reason"),
                    listing=link.get("listing"),
                    listing_key=link.get("listing_key"),
                )
                if status in {"excluded_from_scope", "detect_only"}:
                    # a recorded decision needs no probing and no download
                    pass
                elif status == "known" and link["url"] not in known_urls and filename.casefold() in unsourced and not all(
                    (candidate["document_id"], link["url"]) in verified_before for candidate in unsourced[filename.casefold()]
                ):
                    # Known by name only: the library holds these bytes with no URL on
                    # record. Fetch once and keep the URL only on an exact byte match;
                    # once verified, later scans probe it by its headers below.
                    try:
                        data, metadata = fetcher.get(request_url)
                    except Exception as exc:
                        verification_errors.append({"url": item.url, "error": f"{type(exc).__name__}: {exc}"})
                    else:
                        item.sha256, item.bytes = hashlib.sha256(data).hexdigest(), len(data)
                        item.etag = metadata.get("etag") or None
                        item.last_modified = metadata.get("last_modified") or None
                        item.content_length = metadata.get("content_length") or None
                        provenance.extend(verify_provenance(library_root, unsourced[filename.casefold()], item, data, metadata))
                # With no corpus (portable bootstrap), all discovered material is
                # quarantine intake. Known items remain cheap HEAD probes below.
                elif download and status in {"missing_from_manifest", "manifest_not_checked"} and (
                    not wanted or any(wanted in part.casefold() for part in (link["url"], link["text"], filename))
                ):
                    # One dead link on a listing must not hide the rest of the page:
                    # a 404 here once stopped the scan before it reached the VOI list
                    # (2026-11-15). The failure is reported and the scan goes on.
                    try:
                        data, metadata = fetcher.get(request_url)
                    except Exception as exc:
                        verification_errors.append({"url": item.url, "error": f"{type(exc).__name__}: {exc}"})
                        fetch_failed = True
                    else:
                        source_folder = quarantine_run / source_id
                        source_folder.mkdir(parents=True, exist_ok=True)
                        stored = quarantine_filename(filename, metadata)
                        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", stored).strip("._") or hashlib.sha256(item.url.encode()).hexdigest()[:16]
                        destination = source_folder / safe_name
                        if destination.exists():
                            destination = source_folder / f"{destination.stem}-{hashlib.sha256(item.url.encode()).hexdigest()[:8]}{destination.suffix}"
                        destination.write_bytes(data)
                        item.downloaded_path = str(destination.resolve())
                        item.sha256 = hashlib.sha256(data).hexdigest()
                        item.bytes = len(data)
                        item.content_type = metadata.get("content_type") or mimetypes.guess_type(filename)[0]
                        item.etag = metadata.get("etag") or None
                        item.last_modified = metadata.get("last_modified") or None
                        item.content_length = metadata.get("content_length") or None
                        intake_packages.append(write_intake_package(destination, item, metadata, source))
                elif source_verify:
                    # A document already in the manifest can still be revised in
                    # place. Probe its headers so a same-URL revision is visible.
                    try:
                        headers = fetcher.head(request_url)
                    except Exception as exc:
                        verification_errors.append({"url": item.url, "error": f"{type(exc).__name__}: {exc}"})
                    else:
                        if not any(headers.get(field) for field in ("etag", "last_modified", "content_length")):
                            # The header check came back with no file details: odni.gov
                            # answers a HEAD on /download/<id>/ with a web page. Download
                            # the file and compare its bytes instead, so the document is
                            # checked rather than left unverified on every scan (owner,
                            # 2026-12-13). Nothing is written to quarantine here.
                            try:
                                probe_data, headers = fetcher.get(request_url)
                            except Exception as exc:
                                verification_errors.append({"url": item.url, "error": f"{type(exc).__name__}: {exc}"})
                                headers = {}
                            else:
                                if (headers.get("content_type") or "").startswith("text/html"):
                                    # a web page again, not the file: its bytes prove
                                    # nothing about the document, so it stays unverified
                                    headers = {}
                                else:
                                    probed = (probe_data, headers)
                                    item.sha256, item.bytes = hashlib.sha256(probe_data).hexdigest(), len(probe_data)
                        item.etag = headers.get("etag") or None
                        item.last_modified = headers.get("last_modified") or None
                        item.content_length = headers.get("content_length") or None
                        item.content_type = item.content_type or headers.get("content_type")
                record = {
                    "inferred_filename": filename,
                    "sha256": item.sha256,
                    "etag": item.etag,
                    "last_modified": item.last_modified,
                    "content_length": item.content_length,
                }
                if item.listing_key:
                    record["listing_key"] = item.listing_key
                    record["listing_fingerprint"] = listing_fingerprint(item.listing)
                if previous_documents is None:
                    # nothing to compare against yet; do not report the whole
                    # source as newly discovered on its first scan
                    item.change_signal, differing = "baseline", []
                else:
                    previous = previous_documents.get(item.url)
                    if previous is None and item.listing_key:
                        previous = previous_by_key.get(item.listing_key)
                    item.change_signal, differing = compare_fingerprints(previous, record)
                item.changed_fields = differing or None
                if item.change_signal == "changed":
                    changed.append({"url": item.url, "inferred_filename": filename, "status": status, "changed_fields": differing,
                                    **({"listing_key": item.listing_key} if item.listing_key else {})})
                    data = None
                    if download and source_acquire and status != "detect_only" and not item.downloaded_path and probed is not None:
                        # already downloaded for the comparison above
                        data, metadata = probed
                    elif download and source_acquire and status != "detect_only" and not item.downloaded_path:
                        try:
                            data, metadata = fetcher.get(request_url)
                        except Exception as exc:
                            verification_errors.append({"url": item.url, "error": f"{type(exc).__name__}: {exc}"})
                            # The changed file was not obtained. Keep the previous
                            # details in the snapshot, or the next scan calls it
                            # unchanged and it is never quarantined.
                            record.update({field: previous.get(field) for field in FINGERPRINT_FIELDS if field in record})
                    if data is not None:
                        source_folder = quarantine_run / source_id
                        source_folder.mkdir(parents=True, exist_ok=True)
                        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", quarantine_filename(filename, metadata)).strip("._") or "document"
                        destination = source_folder / f"{hashlib.sha256(item.url.encode()).hexdigest()[:12]}-{safe_name}"
                        destination.write_bytes(data)
                        item.downloaded_path = str(destination.resolve())
                        item.sha256, item.bytes = hashlib.sha256(data).hexdigest(), len(data)
                        item.content_type = metadata.get("content_type") or mimetypes.guess_type(filename)[0]
                        intake_packages.append(write_intake_package(destination, item, metadata, source))
                        record["sha256"] = item.sha256
                if previous_documents is not None and not any(record.get(field) for field in FINGERPRINT_FIELDS[:4]):
                    # Nothing about the file was read this run (the check failed or
                    # was not made). Keep the last details in the snapshot, or the
                    # next scan has nothing to compare against and a file replaced
                    # meanwhile is taken as the baseline (owner, 2026-12-14). This
                    # run still reports the document as unverified.
                    last = previous_documents.get(item.url) or (previous_by_key.get(item.listing_key) if item.listing_key else None)
                    if last:
                        record.update({field: last.get(field) for field in FINGERPRINT_FIELDS[:4]})
                # A new file that could not be fetched is left out of the snapshot:
                # recorded, the next scan would count it as listed before the
                # watch began and never try it again.
                if not (appeared and fetch_failed):
                    current_documents[item.url] = record
                items.append(item)
                source_items.append(item)
            baseline_established = previous_documents is not None
            previous_urls = set(previous_documents) if previous_documents is not None else set()
            current_urls = {item.url for item in source_items}
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot_path.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "source_id": source_id,
                        "scanned_at": now,
                        "documents": current_documents,
                        "document_urls": sorted(current_urls),
                        "pages": pages,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            previous_keys = set(previous_by_key)
            current_keys = {item.listing_key for item in source_items if item.listing_key}
            sources_report.append({
                "source_id": source_id,
                "status": "ok",
                "kind": crawl_stats.get("kind", "links"),
                # its documents are read in full and kept, discarded or held before
                # any intake (Policy Watch R6-R11; config/triage_rubric.json)
                "triage": bool(source.get("triage")),
                "pages_scanned": len(pages),
                "documents_seen": len(source_items),
                # counted, never downloaded or snapshotted (requirement R1)
                "out_of_scope": crawl_stats.get("out_of_scope", 0),
                "out_of_scope_examples": crawl_stats.get("out_of_scope_examples", []),
                "items_without_document": crawl_stats.get("items_without_document", []),
                # A listed document that left its listing. Not a cancellation: that
                # needs the publisher's own notice (requirement R3).
                "removed_listing_keys_since_previous_scan": sorted(previous_keys - current_keys) if baseline_established else [],
                "baseline_established": baseline_established,
                "known_documents_verified": source_verify,
                "new_urls_since_previous_scan": sorted(current_urls - previous_urls) if baseline_established else [],
                "removed_urls_since_previous_scan": sorted(previous_urls - current_urls),
                "changed_since_previous_scan": sorted(changed, key=lambda entry: entry["url"]),
                "candidates_for_review": sorted(item.url for item in source_items if needs_review(item)),
                "excluded": [
                    {"url": item.url, "reason": item.exclusion_reason}
                    for item in source_items
                    if item.status == "excluded_from_scope"
                ],
                "intake_packages": intake_packages,
                # A document never probed by design (a recorded exclusion, or one
                # watched through its listing only) cannot be verified; listing it
                # here would fail the source on every scan after its baseline.
                "unverified_documents": sorted(
                    item.url for item in source_items
                    if item.change_signal == "unverified" and item.status not in {"excluded_from_scope", "detect_only"}
                ),
                "verification_errors": verification_errors,
            })
        except Exception as exc:  # a failed source must not abort or publish anything
            sources_report.append({"source_id": source_id, "status": "error", "error": f"{type(exc).__name__}: {exc}"})

    report = {
        "schema_version": "1.0",
        "run_id": run_id,
        "created_at": now,
        "library_root": str(library_root.resolve()) if library_root is not None else None,
        "manifest_checked": library_root is not None,
        "download_enabled": download,
        "download_match": download_match,
        "verify_known_enabled": verify_known,
        "publication_performed": False,
        "sources": sources_report,
        "browser_only_sources": browser_only,
        "counts": {
            "documents_seen": len(items),
            "detect_only": sum(item.status == "detect_only" for item in items),
            "listed_before_watch": sum(item.status == "listed_before_watch" for item in items),
            "known": sum(item.status == "known" for item in items),
            "missing_from_manifest": sum(item.status == "missing_from_manifest" for item in items),
            "manifest_not_checked": sum(item.status == "manifest_not_checked" for item in items),
            "excluded_from_scope": sum(item.status == "excluded_from_scope" for item in items),
            "changed_since_previous_scan": sum(item.change_signal == "changed" for item in items),
            "new_to_snapshot": sum(item.change_signal == "new_to_snapshot" for item in items),
            "unverified": sum(item.change_signal == "unverified" for item in items),
            "downloaded_to_quarantine": sum(item.downloaded_path is not None for item in items),
            "provenance_verified": sum(row["status"] == "verified" for row in provenance),
            "provenance_bytes_differ": sum(row["status"] == "bytes_differ" for row in provenance),
        },
        "candidates": [asdict(item) for item in items if needs_review(item)],
        "provenance": provenance,
    }
    (run_dir / "discovery-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if provenance:
        # Durable across runs: the Archivist's Evidence Reviewer turns verified rows
        # into reviewed provenance decisions. bytes_differ rows mean the source moved on
        # (or is a different document) and need review, never an automatic URL.
        ledger = state_dir / "provenance" / "provenance.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.open("a", encoding="utf-8", newline="\n") as handle:
            for row in provenance:
                handle.write(json.dumps({**row, "run_id": run_id}, separators=(",", ":")) + "\n")
    with (run_dir / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for item in items:
            if needs_review(item):
                handle.write(json.dumps(asdict(item), separators=(",", ":")) + "\n")
    return report


def capture_listing(registry_path: Path, source_id: str, output: Path) -> dict[str, Any]:
    """Save one source's listing page in the browser-capture format.

    The capture format (schemas/browser-scan-page.schema.json) was written for
    pages a browser had to read. When the official page answers a direct
    request, this records the same thing without a browser, so a consumer that
    needs the listing as evidence (the guidance site's source-link import) gets
    one file in one format either way. It reads the registry's own URL for the
    source and, when the source's scope allows (`max_depth`, `max_pages`,
    `crawl_path_prefix`), the pages `discover` would read below it, one page
    record each; it writes only `output`. Any page in scope that does not answer
    as a page with links stops the capture: a partial listing is never written.
    """
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    source = next((item for item in registry.get("sources", []) if item.get("id") == source_id), None)
    if source is None:
        known = ", ".join(str(item.get("id")) for item in registry.get("sources", []))
        raise KeyError(f"no source {source_id!r} in the registry. Known sources: {known}")
    settings = registry.get("settings", {})
    fetcher = Fetcher(
        user_agent=settings.get("user_agent", "DCSA-Library-Custodian/0.1 (+local-governance-audit)"),
        timeout=float(settings.get("timeout_seconds", 20)),
        max_bytes=int(settings.get("max_response_bytes", 104857600)),
        delay_seconds=float(settings.get("delay_seconds", 0.5)),
        respect_robots=bool(settings.get("respect_robots", True)),
    )
    fetcher.allowed_domains = source.get("allowed_domains", [urllib.parse.urlsplit(source["url"]).hostname])
    page_url = canonicalize_url(source["url"])
    allowed_domains = source.get("allowed_domains", [urllib.parse.urlsplit(source["url"]).hostname])
    max_depth = int(source.get("max_depth", 0))
    max_pages = int(source.get("max_pages", 25))
    prefix = source.get("crawl_path_prefix")
    # The same walk as _crawl_source, so the capture records the pages a scan reads.
    queue: deque[tuple[str, int]] = deque([(page_url, 0)])
    visited: set[str] = set()
    pages: list[dict[str, Any]] = []
    all_links: list[dict[str, str]] = []
    while queue and len(visited) < max_pages:
        url, depth = queue.popleft()
        if url in visited:
            continue
        visited.add(url)
        data, metadata = fetcher.get(url)
        if "html" not in metadata.get("content_type", ""):
            raise ValueError(f"{url} did not answer with a page (content type {metadata.get('content_type')!r})")
        links = extract_links(data.decode("utf-8", errors="replace"), metadata.get("final_url") or url,
                              source.get("root_relative_prefixes"))
        if not links:
            raise ValueError(f"{url} answered with a page that has no links; refusing to record an empty listing")
        pages.append(
            {
                "url": url,
                "captured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "content_fingerprint": hashlib.sha256(data).hexdigest(),
                "links": [{"url": link["url"], "text": link.get("text", "")} for link in links],
            }
        )
        all_links.extend(links)
        for link in links:
            target = link["url"]
            if urllib.parse.urlsplit(target).scheme != "https" or not domain_allowed(target, allowed_domains):
                continue
            if is_document_link(target, link.get("text", "")):
                continue
            path = urllib.parse.urlsplit(target).path
            if depth < max_depth and (not prefix or path.casefold().startswith(str(prefix).casefold())):
                queue.append((canonicalize_url(target), depth + 1))
    captured_at = pages[-1]["captured_at"]
    capture = {"schema_version": "1.0", "source_id": source_id, "captured_at": captured_at, "pages": pages}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(capture, indent=1) + "\n", encoding="utf-8", newline="\n")
    documents = len({link["url"] for link in all_links if is_document_link(link["url"], link.get("text", ""))})
    return {"source_id": source_id, "url": page_url, "output": str(output.resolve()), "pages": [page["url"] for page in pages],
            "links": len(all_links), "document_links": documents, "captured_at": captured_at}


def preflight(registry_path: Path, source_id: str, match: str | None = None) -> dict[str, Any]:
    """Fetch one source and report what the parser can actually see.

    Writes nothing — no snapshot, no report, no baseline. This exists so that
    "is this source working" can be answered without perturbing the state that
    change detection depends on, and without touching the library.
    """
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    source = next((item for item in registry.get("sources", []) if item.get("id") == source_id), None)
    if source is None:
        known = ", ".join(str(item.get("id")) for item in registry.get("sources", []))
        raise KeyError(f"no source {source_id!r} in the registry. Known sources: {known}")

    settings = registry.get("settings", {})
    fetcher = Fetcher(
        user_agent=settings.get("user_agent", "DCSA-Library-Custodian/0.1 (+local-governance-audit)"),
        timeout=float(settings.get("timeout_seconds", 20)),
        max_bytes=int(settings.get("max_response_bytes", 104857600)),
        delay_seconds=float(settings.get("delay_seconds", 0.5)),
        respect_robots=bool(settings.get("respect_robots", True)),
    )

    result: dict[str, Any] = {
        "source_id": source_id,
        "url": source.get("url"),
        "enabled": bool(source.get("enabled", True)),
        "checked_at": utc_now(),
        "match": match,
        "wrote_anything": False,
    }
    source = resolve_scopes(source, registry)
    fetcher.allowed_domains = source.get("allowed_domains", [urllib.parse.urlsplit(source["url"]).hostname])
    stats: dict[str, Any] = {}
    result["kind"] = source.get("kind", "links")
    result["browser_only"] = bool(source.get("browser_only"))
    try:
        documents, pages = _crawl_source(source, fetcher, stats)
    except Exception as exc:
        result.update({"reachable": False, "error": f"{type(exc).__name__}: {exc}", "pages_read": 0, "documents": []})
        return result

    found = []
    for link in documents:
        filename = infer_filename(link["url"], link["text"])
        entry = {"url": link["url"], "anchor_text": link["text"], "inferred_filename": filename}
        if link.get("listing_key"):
            entry["listing_key"] = link["listing_key"]
        found.append(entry)
    result["out_of_scope"] = stats.get("out_of_scope", 0)
    result["items_without_document"] = stats.get("items_without_document", [])

    listed = found
    if match:
        needle = match.casefold()
        listed = [item for item in found if needle in (item["url"] + item["anchor_text"] + item["inferred_filename"]).casefold()]

    result.update(
        {
            "reachable": True,
            "pages_read": len(pages),
            "documents_seen": len(found),
            "documents_listed": len(listed),
            "documents": listed,
        }
    )
    return result


def render_preflight_text(result: dict[str, Any]) -> str:
    lines = [
        f"Preflight - {result['source_id']}",
        "=" * 46,
        f"Source URL: {result['url']}",
        f"Enabled:    {'yes' if result['enabled'] else 'no (a scan would skip it)'}",
    ]

    if not result.get("reachable"):
        lines += [
            "Reachable:  NO",
            f"Error:      {result['error']}",
            "",
            "This tells you nothing about whether the source changed. Check network",
            "access from this machine and re-run. If the page loads in a browser but",
            "not here, the site is rejecting the crawler: use the browser fallback in",
            "references/discovery.md. Do not spoof a user agent or disable robots handling.",
            "",
            "Nothing was written.",
        ]
        return "\n".join(lines) + "\n"

    lines += [
        "Reachable:  yes",
        f"Pages read: {result['pages_read']}",
        f"Documents:  {result['documents_seen']} found",
    ]
    if result.get("kind", "links") != "links":
        lines.append(f"Kind:       {result['kind']}")
    if result.get("out_of_scope"):
        lines.append(f"Out of scope: {result['out_of_scope']} listed documents the source's scope leaves out (never downloaded)")
    if result.get("items_without_document"):
        lines.append(f"No document: {len(result['items_without_document'])} feed item(s) whose page had no matching document link")
    if result.get("browser_only"):
        lines.append("Browser:    this source is browser-only; a scan skips it. Use the browser fallback.")
    if result["match"]:
        lines.append(f"Filter:     {result['match']!r} -> {result['documents_listed']} shown")

    if result["documents_seen"] == 0:
        lines += [
            "",
            "No document links were found on that page.",
            "If you can see documents on it in a browser, they are rendered by script",
            "and the plain parser cannot see them. Capture the page with the browser",
            "fallback and import it with browser-import. A scheduled scan pointed at",
            "this source would report nothing, forever, and look healthy doing it.",
        ]
    elif not result["documents"]:
        lines += ["", f"No document matched {result['match']!r}, though {result['documents_seen']} were found."]
    else:
        lines.append("")
        for item in result["documents"]:
            lines.append(f"  {item['inferred_filename']}")
            lines.append(f"    {item['url']}")

    lines += ["", "Nothing was written. No snapshot, report or baseline changed."]
    return "\n".join(lines) + "\n"


def import_browser_capture(
    library_root: Path,
    registry_path: Path,
    capture_path: Path,
    state_dir: Path,
) -> dict[str, Any]:
    """Validate and import a page-by-page browser scan without downloading or publishing."""
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    capture = json.loads(capture_path.read_text(encoding="utf-8-sig"))
    source_id = capture.get("source_id")
    source = next((item for item in registry.get("sources", []) if item.get("id") == source_id and item.get("enabled", True)), None)
    if source is None:
        raise ValueError(f"capture source_id is not enabled in the registry: {source_id!r}")

    pages = capture.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("browser capture must contain at least one page")

    allowed_domains = source["allowed_domains"]
    known_filenames, known_urls = load_known_documents(library_root)
    now = utc_now()
    run_dir = make_run_dir(state_dir / "browser-scans", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-browser"))
    run_id = run_dir.name
    documents: dict[str, dict[str, str]] = {}
    accepted_pages: list[dict[str, Any]] = []
    rejected_pages: list[dict[str, str]] = []
    rejected_links = 0

    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("url"), str):
            rejected_pages.append({"url": "", "reason": "invalid_page_record"})
            continue
        page_url = canonicalize_url(page["url"])
        if urllib.parse.urlsplit(page_url).scheme != "https" or not domain_allowed(page_url, allowed_domains):
            rejected_pages.append({"url": page_url, "reason": "outside_registry_allowlist"})
            continue
        links = page.get("links", [])
        if not isinstance(links, list):
            rejected_pages.append({"url": page_url, "reason": "links_not_array"})
            continue
        accepted_page = {
            "url": page_url,
            "title": str(page.get("title", "")),
            "captured_at": str(page.get("captured_at", capture.get("captured_at", now))),
            "content_fingerprint": page.get("content_fingerprint"),
            "link_count": len(links),
        }
        accepted_pages.append(accepted_page)
        for link in links:
            if not isinstance(link, dict) or not isinstance(link.get("url"), str):
                rejected_links += 1
                continue
            url = canonicalize_url(urllib.parse.urljoin(page_url, link["url"]))
            text_value = str(link.get("text", ""))
            if urllib.parse.urlsplit(url).scheme != "https" or not domain_allowed(url, allowed_domains):
                rejected_links += 1
                continue
            if is_document_link(url, text_value, source.get("document_path_patterns")):
                documents[url] = {"url": url, "text": text_value, "found_on_page": page_url}

    items: list[WebItem] = []
    for link in documents.values():
        filename = infer_filename(link["url"], link["text"])
        status = "known" if link["url"] in known_urls or filename.casefold() in known_filenames else "missing_from_manifest"
        items.append(
            WebItem(
                source_id=source_id,
                url=link["url"],
                anchor_text=link["text"],
                inferred_filename=filename,
                status=status,
                discovered_at=now,
                authority_hint=source.get("authority_hint", "unreviewed_official_source"),
                lifecycle_hint="unverified",
            )
        )

    snapshot_path = state_dir / "snapshots" / f"browser-{source_id}.json"
    previous_documents = load_snapshot_documents(snapshot_path)
    baseline_established = previous_documents is not None
    previous_urls = set(previous_documents) if previous_documents is not None else set()
    current_documents: dict[str, dict[str, Any]] = {}
    for item in items:
        record = {"inferred_filename": item.inferred_filename, "sha256": None, "etag": None, "last_modified": None, "content_length": None}
        previous_record = previous_documents.get(item.url) if previous_documents is not None else None
        item.change_signal, differing = compare_fingerprints(previous_record, record)
        item.changed_fields = differing or None
        current_documents[item.url] = record
    current_urls = {item.url for item in items}
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "source_id": source_id,
                "scanned_at": now,
                "scan_mode": "browser",
                "documents": current_documents,
                "document_urls": sorted(current_urls),
                "pages": accepted_pages,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    report = {
        "schema_version": "1.0",
        "run_id": run_id,
        "created_at": now,
        "scan_mode": "browser_capture_import",
        "source_id": source_id,
        "library_root": str(library_root.resolve()),
        "capture_file": str(capture_path.resolve()),
        "publication_performed": False,
        "counts": {
            "pages_accepted": len(accepted_pages),
            "pages_rejected": len(rejected_pages),
            "document_links_seen": len(items),
            "known": sum(item.status == "known" for item in items),
            "missing_from_manifest": sum(item.status == "missing_from_manifest" for item in items),
            "links_rejected": rejected_links,
        },
        "baseline_established": baseline_established,
        "known_documents_verified": False,
        "new_urls_since_previous_scan": sorted(current_urls - previous_urls) if baseline_established else [],
        "removed_urls_since_previous_scan": sorted(previous_urls - current_urls),
        "rejected_pages": rejected_pages,
        "candidates": [asdict(item) for item in items if needs_review(item)],
    }
    (run_dir / "browser-import-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (run_dir / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for item in items:
            if needs_review(item):
                handle.write(json.dumps(asdict(item), separators=(",", ":")) + "\n")
    return report
