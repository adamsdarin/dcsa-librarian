"""Structured official listings: sources whose documents are table rows, feed
items or API results rather than plain links on a page.

Added 2026-11-18 for Policy Watch (fsotools-website docs/policy-watch/REQUIREMENTS.md).
Each parser turns one response into document records shaped like the link
records `discovery._crawl_source` already returns ({"url", "text"}), plus:

- ``listing``: what the publisher states about the document in its listing
  (number, title, dates). These are claims, not findings; the Archivist checks
  them against the document itself before anything is released.
- ``listing_key``: a stable identity for the listed document across scans. A DoD
  issuance's PDF address carries a version token that changes on every
  revision, so the address cannot be the identity; the issuance number can.

Nothing here fetches anything, writes anything or decides currency.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
from datetime import datetime
from html.parser import HTMLParser
from typing import Any
from xml.etree import ElementTree


# ---- scope ----

def _term_patterns(values: list[str] | None) -> list[re.Pattern[str]]:
    # A term matches as a whole word or phrase, case-insensitively: "SCI" must
    # not match "science", and "clearance" must match "Clearances".
    return [re.compile(rf"(?<![A-Za-z0-9]){re.escape(value)}(?:s|es)?(?![A-Za-z0-9])", re.IGNORECASE) for value in values or []]


def scope_decision(scope: dict[str, Any] | None, text: str, number: str | None = None, form: str | None = None,
                   url: str | None = None) -> str | None:
    """Return None when a document is in scope, else the reason it is not.

    ``scope`` may name ``series`` (DoD issuance number prefixes such as "5200"),
    ``numbers`` (individual issuances), ``forms`` (a watchlist of form numbers
    such as "DD 254" or "SF 312", matched exactly: DD 441 does not cover
    DD 441-1), ``terms`` (words or phrases in the title), and
    ``exclude_numbers`` / ``exclude_terms``. An exclusion wins. With no
    inclusion rule at all, everything not excluded is in scope.

    Two more exclusions (Policy Watch R39, 2026-12-04): ``extensions`` keeps only
    documents whose address ends in one of those file types (".pdf"), for pages
    that link Word and Excel files under titles that do not say so; it applies
    only when the caller passes the ``url``. ``exclude_scope`` (another scope,
    resolved by name in discovery.resolve_scopes) leaves to that scope every
    document it covers, so two sources reading one listing never report the same
    document twice.

    ``exclude_paths`` leaves out documents whose address path starts with one of
    those prefixes (2026-12-24: the posters CDSE's toolkit pages link beside the
    job aids). Like ``extensions``, it needs the ``url``.
    """
    if not scope:
        return None
    key = issuance_key(number) if number else None
    if key and key in {issuance_key(value) for value in scope.get("exclude_numbers", [])}:
        return "excluded_number"
    if any(pattern.search(text) for pattern in _term_patterns(scope.get("exclude_terms"))):
        return "excluded_term"
    extensions = {value.casefold() for value in scope.get("extensions") or []}
    if extensions and url is not None:
        name = urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]
        suffix = "." + name.rpartition(".")[2].casefold() if "." in name else ""
        if suffix not in extensions:
            return "excluded_extension"
    prefixes = tuple(value.casefold() for value in scope.get("exclude_paths") or [])
    if prefixes and url is not None and urllib.parse.unquote(urllib.parse.urlsplit(url).path).casefold().startswith(prefixes):
        return "excluded_path"
    other = scope.get("exclude_scope")
    if isinstance(other, dict) and scope_decision(other, text, number, form, url) is None:
        return "covered_by_other_scope"
    series, numbers, terms = scope.get("series") or [], scope.get("numbers") or [], scope.get("terms") or []
    forms = scope.get("forms") or []
    if not (series or numbers or terms or forms):
        return None
    if form and form_key(form) in {form_key(value) for value in forms}:
        return None
    if key:
        core = key.split(" ")[1] if " " in key else key
        if any(core.startswith(f"{prefix}.") for prefix in series):
            return None
        for value in numbers:
            wanted = issuance_key(value)
            # "DoDI 1400.25" on the watchlist covers every volume; "DoDI 1400.25 V731" only that one
            if key == wanted or (len(wanted.split(" ")) == 2 and key.startswith(wanted + " ")):
                return None
    if any(pattern.search(text) for pattern in _term_patterns(terms)):
        return None
    return "out_of_scope"


# ---- DoD issuance numbers ----

_CORE = re.compile(r"(\d{4})\.(\d{2})")
_VOLUME = re.compile(r"(?:\bV|\bVol\.?|\bVolume)\s*(\d+)", re.IGNORECASE)
_TYPE = re.compile(r"\bDo[DW]\s*([DIM])\b|\bDo[DW]([DIM])\b", re.IGNORECASE)
_DTM = re.compile(r"DTM[-\s]?(\d{2})-(\d{3})", re.IGNORECASE)


def issuance_key(number: str | None, default_type: str | None = None) -> str:
    """A stable identity for a DoD issuance number.

    "DoDI 5200.02", "DoWI 5200.02" and "DoD Instruction 5200.02" are one
    issuance, and "DoDM 5200.02" is a different one, so the key keeps the type
    letter and drops the DoD/DoW prefix. Volumes stay distinct.
    """
    text = re.sub(r"\s+", " ", str(number or "")).strip()
    dtm = _DTM.search(text)
    if dtm:
        return f"DTM {dtm[1]}-{dtm[2]}"
    core = _CORE.search(text)
    if not core:
        return text.upper()
    kind = _TYPE.search(text)
    letter = (kind[1] or kind[2]).upper() if kind else None
    if not letter:
        if re.search(r"-M\b", text) or re.search(r"\bManual\b", text, re.IGNORECASE):
            letter = "M"
        elif re.search(r"\bInstruction\b", text, re.IGNORECASE):
            letter = "I"
        elif re.search(r"\bDirective\b", text, re.IGNORECASE):
            letter = "D"
        else:
            letter = (default_type or "?").upper()
    volume = _VOLUME.search(text[core.end():])
    return f"{letter} {core[1]}.{core[2]}" + (f" V{int(volume[1])}" if volume else "")


def us_date(value: str) -> str | None:
    """"4/3/2017" -> "2017-04-03"; anything else -> None (never guessed)."""
    value = (value or "").strip()
    try:
        return datetime.strptime(value, "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


class _TableParser(HTMLParser):
    """Every table on a page as rows of cells: each cell's text and its first link."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[dict[str, Any]]]] = []
        self._stack: list[list[list[dict[str, Any]]]] = []
        self._cell: dict[str, Any] | None = None
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.casefold()
        if tag in {"style", "script"}:
            self._skip += 1
        elif tag == "table":
            self._stack.append([])
        elif tag == "tr" and self._stack:
            self._stack[-1].append([])
        elif tag in {"td", "th"} and self._stack and self._stack[-1]:
            self._cell = {"text": [], "href": None, "header": tag == "th"}
            self._stack[-1][-1].append(self._cell)
        elif tag == "a" and self._cell is not None and self._cell["href"] is None:
            self._cell["href"] = dict(attrs).get("href")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag in {"style", "script"} and self._skip:
            self._skip -= 1
        elif tag in {"td", "th"}:
            self._cell = None
        elif tag == "table" and self._stack:
            self.tables.append(self._stack.pop())
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None and not self._skip:
            self._cell["text"].append(data)


_COLUMNS = {
    "issuance #": "number",
    "issuance date": "issued",
    "issuance subject": "subject",
    "ch #": "change",
    "ch date": "change_date",
    "exp date": "expires",
}


def parse_issuance_tables(html: str, base_url: str, default_type: str | None = None) -> list[dict[str, Any]]:
    """Rows of the DoD Directives Division listing tables (dodd, dodi, dodm, dtm).

    Columns are found by their header text, not their position: the DTM table
    has an expiration column the others lack. A row without a link to its
    issuance is skipped, because there is nothing to acquire.
    """
    parser = _TableParser()
    parser.feed(html)
    rows: list[dict[str, Any]] = []
    for table in parser.tables:
        if not table:
            continue
        header = [re.sub(r"\s+", " ", "".join(cell["text"])).strip().casefold() for cell in table[0]]
        if "issuance #" not in header:
            continue
        columns = {index: _COLUMNS[name] for index, name in enumerate(header) if name in _COLUMNS}
        for cells in table[1:]:
            values: dict[str, Any] = {}
            href = None
            for index, cell in enumerate(cells):
                name = columns.get(index)
                if not name:
                    continue
                values[name] = re.sub(r"\s+", " ", "".join(cell["text"])).replace("\xa0", " ").strip()
                if name == "number":
                    href = cell["href"]
            number = values.get("number")
            if not number or not href or href.startswith(("mailto:", "#")):
                continue
            url = urllib.parse.urljoin(base_url, href)
            row = {
                "number": number,
                "subject": values.get("subject") or "",
                "issued": us_date(values.get("issued", "")),
                "change": values.get("change") or None,
                "change_date": us_date(values.get("change_date", "")),
                "url": url,
            }
            if "expires" in values:
                row["expires"] = us_date(values["expires"])
            rows.append({
                "url": url,
                "text": f"{number} {row['subject']}".strip(),
                "listing_key": issuance_key(number, default_type),
                "listing": row,
                "number": number,
            })
    return rows


# ---- forms ----

_FORM = re.compile(r"^(DD|SF|OF|SD|GSA|OPM)\s*-?\s*0*(\d+)\s*(.*)$", re.IGNORECASE)


def form_key(number: str | None) -> str:
    """A stable identity for a form number.

    WHS lists "DD254" and links its file as "DD 254"; GSA lists "SF312"; OPM
    lists "SF 86". Prefix and number are kept, spacing and leading zeros are
    not, and a suffix stays part of the identity: "DD 441-1", "SF 85P-S" and
    "DD 2962V2" are forms of their own.
    """
    text = re.sub(r"\s+", " ", str(number or "").replace("\xa0", " ")).strip()
    match = _FORM.match(text)
    if not match:
        return text.upper()
    suffix = re.sub(r"\s+", "", match[3]).upper()
    return f"{match[1].upper()} {match[2]}{suffix}"


def edition_date(value: str) -> str | None:
    """"4/1/2018" -> "2018-04-01", "12/2023" -> "2023-12"; "Obsolete" or anything else -> None."""
    value = (value or "").strip()
    full = us_date(value)
    if full:
        return full
    try:
        return datetime.strptime(value, "%m/%Y").strftime("%Y-%m")
    except ValueError:
        return None


def _cell_text(cell: dict[str, Any]) -> str:
    return re.sub(r"\s+", " ", "".join(cell["text"]).replace("\xa0", " ")).strip()


def _form_column(header: str) -> str | None:
    if "number" in header or header == "form":
        return "number"
    if "title" in header:
        return "title"
    if "edition" in header or "revision" in header:
        return "edition"
    if "controlled" in header:
        return "controlled"
    if header == "opr":
        return "opr"
    return None


def parse_forms_table(html: str, base_url: str) -> list[dict[str, Any]]:
    """Rows of a forms listing: the WHS DoD Forms Management Program's DD form
    pages, GSA's forms library and OPM's standard forms.

    Columns are found by header text ("Number" or "Form", "Title", "Edition Date"
    or "Revision", "Controlled", "OPR"), so the three publishers' tables read
    alike. A row's ``link`` is its number cell's link, else its title cell's:
    a page about the form (WHS, GSA) or the form's file itself (OPM). A row with
    no link is skipped, because there is nothing to follow.
    """
    parser = _TableParser()
    parser.feed(html)
    rows: list[dict[str, Any]] = []
    for table in parser.tables:
        if not table:
            continue
        columns = {index: name for index, cell in enumerate(table[0]) if (name := _form_column(_cell_text(cell).casefold()))}
        if not {"number", "title"} <= set(columns.values()):
            continue
        for cells in table[1:]:
            values: dict[str, str] = {}
            links: dict[str, str | None] = {}
            for index, cell in enumerate(cells):
                name = columns.get(index)
                if name:
                    values[name] = _cell_text(cell)
                    links[name] = cell["href"]
            number = values.get("number")
            href = next((link for link in (links.get("number"), links.get("title"))
                         if link and not link.startswith(("mailto:", "#", "javascript:"))), None)
            if not number or not href:
                continue
            key = form_key(number)
            listing: dict[str, Any] = {"number": number, "form": key, "title": values.get("title", "")}
            if "edition" in values:
                listing["edition"] = values["edition"]
                listing["edition_date"] = edition_date(values["edition"])
            if "controlled" in values:
                answer = values["controlled"].casefold()
                listing["controlled"] = True if answer.startswith("y") else False if answer.startswith("n") else None
            if "opr" in values:
                listing["opr"] = values["opr"]
            rows.append({
                "link": urllib.parse.urljoin(base_url, href),
                "text": f"{number} {listing['title']}".strip(),
                "form": key,
                "listing_key": key,
                "listing": listing,
            })
    return rows


# ---- feeds ----

def parse_rss(xml: bytes) -> list[dict[str, str]]:
    """Items of an RSS 2.0 feed: title, link, description, published, guid."""
    root = ElementTree.fromstring(xml)
    items = []
    for item in root.iter("item"):
        def text(tag: str) -> str:
            node = item.find(tag)
            return re.sub(r"\s+", " ", (node.text or "") if node is not None else "").strip()
        link = text("link")
        if not link:
            continue
        items.append({"title": text("title"), "link": link, "description": re.sub(r"<[^>]+>", " ", text("description")).strip(),
                      "published": text("pubDate"), "guid": text("guid") or link})
    return items


# ---- Federal Register API ----

def federal_register_documents(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Documents from one Federal Register API response, each with its official PDF."""
    out = []
    for result in payload.get("results") or []:
        pdf = result.get("pdf_url")
        number = result.get("document_number")
        if not pdf or not number:
            continue
        listing = {
            "document_number": number,
            "title": result.get("title") or "",
            "type": result.get("type"),
            "publication_date": result.get("publication_date"),
            "agencies": [agency.get("name") for agency in result.get("agencies") or [] if isinstance(agency, dict) and agency.get("name")],
            "abstract": (result.get("abstract") or "")[:600],
            "html_url": result.get("html_url"),
            "url": pdf,
        }
        out.append({"url": pdf, "text": listing["title"], "listing_key": f"FR {number}", "listing": listing,
                    "scope_text": f"{listing['title']} {listing['abstract']}"})
    return out


# ---- eCFR versioner API ----

def ecfr_latest_amendment(payload: dict[str, Any]) -> str | None:
    """The newest amendment date across a part's section versions, or None."""
    dates = [str(version.get("amendment_date")) for version in payload.get("content_versions") or [] if version.get("amendment_date")]
    return max(dates) if dates else None


# ---- fingerprints ----

def listing_fingerprint(listing: dict[str, Any] | None) -> str | None:
    """A change in anything the publisher states about a document, as one value."""
    if not listing:
        return None
    return hashlib.sha256(json.dumps(listing, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:32]
