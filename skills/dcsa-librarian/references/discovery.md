# Official-source discovery

Use `config/source_registry.json` as the allowlist. A search engine may help identify a potential official registry, but a result becomes eligible only after validating the canonical government source and adding that registry deliberately.

## Discovery rules

- Stay within configured HTTPS domains and path scopes.
- Honor robots rules, request delays, maximum pages, timeouts, and response-size caps.
- Record requested and resolved URLs, retrieval time, HTTP metadata, source bytes, and SHA-256 when downloading.
- Compare canonical URLs and filenames to the manifest, then use content hashes during intake review.
- Label newly found, disappeared, renamed, or changed items for review. Do not interpret disappearance as rescission.
- Do not assign `current`, `rescinded`, `superseded`, controlling authority, or applicability without explicit official evidence.
- DOHA decisions are case-research evidence, not controlling policy. Preserve hearing/appeal relationships and stable case IDs.
- Do not download authentication-gated, access-controlled, personal, export-controlled, or non-public material.

The `--download` option writes only to the independent project's quarantine directory. Publication requires a separate reviewed release workflow.

`--download-match <text>` narrows what `--download` fetches to documents whose URL, link text or filename contains the text. Every other document on the page is still seen and reported as a candidate; it just is not quarantined again. A scheduled job that names an `expect` value applies it as its download match, so the Voice of Industry watch quarantines the awaited issue and not the rest of the NISP Tools page on every poll. One document that fails to download is recorded under `verification_errors` and the scan goes on.

## The monthly Voice of Industry

```
python custodian.py discover --library <library> --source dcsa-nisp-tools --download --download-match voi
python custodian.py capture-listing --source dcsa-nisp-tools --output state/captures/nisp-tools-<YYYYMMDD>.json
```

The first command quarantines any Voice of Industry the manifest lacks, with its original bytes, SHA-256 and `.intake.json` (`requested_source_uri` is the official address; `publisher_claim` is the link text, which carries the issue's month). The second saves the listing in the capture format, which the guidance site's source-link import needs as evidence of what DCSA lists. Since DCSA's redesign (found 2026-11-30) the listing is three pages: the registered hub, and under its own path `NISP-Resources/` (the ISLs) and `Voice-of-Industry-VOI-Newsletters/` (the issues). The registry scope for `dcsa-nisp-tools` (`max_depth` 1, `max_pages` 4, `crawl_path_prefix` the hub's path) covers them, and `capture-listing` writes one page record for every page that scope reaches, the same pages `discover` and `preflight` read. Both go by direct request. Use the browser fallback below only when the direct request is refused, and say in the handoff which path was used. "The page was unreachable" and "the page lists no new issue" are different results: never report the first as the second.

## Policy Watch sources

Added 2026-11-18 for fsotools.ai/watch/ (requirements: fsotools-website
`docs/policy-watch/REQUIREMENTS.md`; procedure: fsotools-website `agents/policy-watch.md`).
Eight scheduled jobs in `config/schedule.json` cover them, no source in two:
`policy-watch-dod`, `policy-watch-odni`, `policy-watch-nisp`, `policy-watch-isoo`,
`policy-watch-pac-pmo`, `policy-watch-oversight`, since 2026-12-01
`policy-watch-forms` (see "Forms watch" below), and since 2026-12-04
`policy-watch-cmmc` (source `dodcio-cmmc`: the DoD CIO CMMC page and the pages one
link below it under `/CMMC/`, on dodcio.defense.gov and dowcio.war.gov; scope
`dod-cio-cmmc` leaves out only the site-wide "Strategic Plan" link).

```
python custodian.py scheduled-scan --job policy-watch-dod --library <library> --download
python custodian.py preflight --source dod-issuances-dodi
```

What is new in the registry, all handled in `src/library_custodian/listings.py` and `discovery.py`:

- **`kind`.** `links` (the default, as before), `issuance_table` (the DoD Directives
  Division tables: one document per row, with number, dates and subject), `rss` (a feed
  whose items are report pages; the page's own PDF is the document), `federal_register`
  (API `queries`, each result's official PDF), `ecfr_versions` (the newest amendment
  date of each CFR part) and `forms_table` (a forms listing, one document per watched
  form: see "Forms watch").
- **`listing_row` and `listing_key`.** A structured row travels into the intake package
  as `listing_row`: the publisher's claim, which the Archivist checks against the
  document. The key (a DoD issuance number) identifies a document across scans although
  its address changes: a DoD PDF's `?ver=` token changes on every revision. A changed row
  is reported under `changed_since_previous_scan` with its `listing_key`; a row that left
  the listing is listed under `removed_listing_keys_since_previous_scan`, which is never
  read as a cancellation.
- **`scope`.** Series, watchlist numbers, title terms and exclusions, named once under
  the registry's top-level `scopes`. Out-of-scope documents are counted (`out_of_scope`,
  with examples) and never downloaded or snapshotted. A feed is filtered on title and
  summary before any report page is requested. Two more exclusions (R39, 2026-12-04):
  `extensions` (`[".pdf"]`) keeps only documents whose address ends in one of those file
  types, for pages that link Word and Excel files under titles that do not say so (not
  applied to feeds or forms tables); `exclude_scope` names another scope and leaves to it
  every document it covers, so two sources reading one listing (`dod-security` and
  `dod-cyber`) never report the same document twice.
- **`root_relative_prefixes`.** Path starts that always sit at the site root on that
  source's pages. Every dcsa.mil listing source names `Portals/`: a link written
  `Portals/161/...` without its leading slash is read from the root, not appended to the
  page's address (DCSA's CUI Resources page, 2026-12-22).
- **Host aliases** (`HOST_ALIASES` in `discovery.py`, not a registry key). A
  `/download/<id>/` link on `site.cms.dni.gov` is the `www.odni.gov` document of the same
  id and is requested there; `site.cms.dni.gov` answers `robots.txt` with 403, and the
  robots rule is not relaxed for it.
- **`watch_from_baseline`.** The first scan of such a source only records what it lists
  (`listed_before_watch` in the counts). Later scans report and download only what
  appears or changes. `discover --backfill` offers the earlier documents too; a back-fill
  is the owner's decision.
- **`acquire: false`** (eCFR): detection only, no downloads and no header probes. eCFR's
  robots.txt disallows its full-text API and its pages answer scripts with a block page;
  never try to get past it. The amending rule's text comes from `federal-register-api`.
- **`browser_only`** (DoD Inspector General): skipped by a scan and listed under
  `browser_only_sources`, never reported as scanned. Capture it with the browser fallback
  below and `browser-import`.
- **`triage`.** GAO, DoD IG and OPM sources, and the Federal Register phrase and agency
  queries, find documents that may only mention a subject. What they quarantine is read in
  full against `config/triage_rubric.json` and kept, discarded or held before any
  Archivist intake. A discard is recorded, never a silent delete:

```
python custodian.py exclude --url <official URL> --reason "<one checkable line>" --decided-by "<who>" --source <id> --quarantined <file>
```

  It adds the URL to `config/catalog_exclusions.json` (so later scans count it under
  `excluded` and never offer it again) and removes the quarantined file and its
  `.intake.json` only when the package names that same URL.

Found 2026-11-18 and still true until someone acts on it: DCSA's ISL and personnel
vetting pages link 15 documents that answer 404, so those sources report incomplete on
every scan; assets.performance.gov answers its robots.txt with 403, so Trusted Workforce
documents are detected from the page and acquired through the browser. On a machine
whose Python lacks the `tzdata` package, `scheduled-scan` now uses the schedule's declared
fixed offset and says so in `time_zone_note` instead of crashing; install `tzdata` to get
daylight saving time right.

### Forms watch

Owner, 2026-12-01: "cover if and when DoD forms get updated", as a watchlist of the
security forms FSOs use, not every form. Job `policy-watch-forms`, weekly task
`forms-watch`. Seven `forms_table` sources: the WHS DD form range pages that hold a
watched form (`dod-forms-dd0001-0499`, `-dd1500-1999`, `-dd2000-2499`, `-dd2500-2999`,
`-dd3000-3499`), GSA's forms library (`gsa-forms-library`) and OPM's standard forms
(`opm-standard-forms`). The watchlist is the scopes `dod-security-forms`,
`gsa-security-forms` and `opm-security-forms`, matched by exact form number (`forms`).

- The scope is applied to the listing first, so a form outside the watchlist costs
  no request. The listing key is the form number ("DD 254"); the row carries number,
  title, edition or revision date as stated and normalized (`edition`, `edition_date`),
  WHS's controlled flag and OPR, the form's page and its file.
- WHS and GSA link a page about each form; that page is read for the file matching the
  source's `document_pattern`, preferring a link whose text is the form number (the
  DD 254 page also links its instructions). OPM links the file directly.
- A form whose page offers no file (controlled DD 2501 and DD 2275-1/-2/-3; SF 700,
  ordered through GSA Global Supply) is detection only: its page is its address, it is
  never probed or downloaded, and a new edition date on its row is the finding.
- A revision shows as a new edition date (a changed `listing_fingerprint`) or a changed
  file (`last_modified`, `content_length`). OPM states no revision date.

## Revision detection

A manifest hit proves the library once held that URL. It is not evidence that
the held copy is still what the source publishes today, so `discover` probes
every already-known document with a HEAD request and compares `ETag`,
`Last-Modified`, `Content-Length`, and — for anything downloaded — SHA-256
against the previous scan's snapshot. Each document carries a `change_signal`:

- `changed` — a field present in both scans holds a different value. The
  document becomes a review candidate even though it is already in the manifest.
- `unchanged` — compared on real evidence and identical.
- `unverified` — no field was comparable (the server returned no validators, the
  probe failed, or the snapshot predates this check). Never read this as clean.
- `new_to_snapshot` — no previous record; this scan is its baseline.

A source can opt out with `"verify_known": false` in the registry. That is for
sources whose records are immutable once published — the DOHA decision
collections — where probing each document every scan is cost with no possible
finding. New decisions still surface as new URLs. The command-line flag can
only narrow this further, never widen it: a source that opted out is never
probed.

`baseline_established: false` on a source means there was nothing to compare
against, so an empty change list says nothing about the source. Read
`verification_errors` and `unverified_documents` before concluding a scan was
clean. `--no-verify-known` skips the probes and leaves every known document
`unverified`.

Two source shapes defeat URL-only comparison, and both occur at DCSA:

- **Date-stamped republication.** The FCL Orientation Handbook ships as
  `FCL_Orientation_Handbook_<date>.pdf`, so a revision arrives as a *new URL*.
  Only registered coverage of the hosting section catches it; hashing does not.
- **Announcement-first change.** The Voice of Industry newsletter announces
  guidance updates before or instead of the document moving. Monitoring the
  document alone will lag the announcement.

## Checking a source

```
python custodian.py preflight --source dcsa-nisp-tools
python custodian.py preflight --source dcsa-nisp-tools --match voi
```

`preflight` fetches one source and prints every document link the parser can
see. It writes nothing — no snapshot, no report, no baseline — so it never
perturbs the state change detection depends on, and it is the correct way to
answer "is this source working" and "can the parser see these documents".

Two results matter:

- **Unreachable.** Says nothing about whether the source changed. Check network
  access first. If the page loads in a browser but not here, the site is
  rejecting the crawler: use the browser fallback below.
- **Policy unknown.** `could not read robots.txt (HTTP 403)` means the site
  refused the policy file itself, so whether crawling is permitted is unknown
  and nothing was requested. That is not a refusal by the site's policy and must
  not be reported as one. robots.txt is fetched under the user agent this
  project declares, not Python's default, so that a CDN rejecting scripted
  clients cannot masquerade as a policy decision — but a site may still refuse
  every non-browser client, and then the browser fallback is the way in.
- **Reachable, zero documents.** The links are rendered by script and the plain
  parser cannot see them. A scheduled scan pointed at that source would report
  nothing forever and look healthy doing it. Use the browser fallback.

Never diagnose a source by deleting a document from the corpus. That mutates
the governed product to test a read-only tool, breaks `doctor` parity, and
exercises manifest comparison rather than change detection. To test manifest
classification, point `--library` at a copy.

## Browser fallback

If the direct crawler cannot retrieve `robots.txt`, is rejected by a CDN, or cannot see links rendered by the public page, do not spoof a different client or disable safeguards. Use the available approved browser-control capability to navigate the configured public section normally, page by page.

1. Start only from a URL in `config/source_registry.json`.
2. Traverse breadth-first within that source's configured official domains and relevant section. Keep a visited-URL set, deduplicate canonical URLs, and honor the registry's maximum-page scope.
3. Capture each page URL, title, capture time, optional content fingerprint, and its visible document links. Do not open authentication-gated areas.
4. Save the capture using `schemas/browser-scan-page.schema.json`.
5. Run `python custodian.py browser-import --library <path> --capture <capture.json>`.
6. Review its rejected pages/links and missing-manifest candidates. Do not publish them.

A failed or inaccessible `robots.txt` response is not proof that ordinary browser review is forbidden, and it is not permission to bypass the site's controls. The browser fallback uses the public site as presented to a normal user; the deterministic importer enforces the registry boundary afterward.
