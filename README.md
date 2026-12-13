# DCSA Librarian

This is the model-agnostic intake framework for a governed DCSA evidence library. The DCSA Librarian discovers official-source material, validates proposed acquisitions, and places candidates into quarantine for controlled intake. It is not part of the library corpus and it does not answer FSO questions.

Its two operating planes are deliberately separated:

1. **Integrity plane:** validates organization, manifest truthfulness, human/robot parity, entry-point closure, duplicate identifiers, and SQLite index integrity.
2. **Discovery plane:** checks approved public source registries for new, removed, or changed documents and creates quarantined intake candidates.

Discovery never publishes directly. Internet content remains untrusted until provenance, identity, extraction, parity, authority, lifecycle, and release gates pass.

## Commands

```powershell
python custodian.py doctor --library "C:\path\to\DCSA Library"
python custodian.py discover --library "C:\path\to\DCSA Library"
python custodian.py discover --library "C:\path\to\DCSA Library" --source dcsa-nisp-tools --download
python custodian.py browser-import --library "C:\path\to\DCSA Library" --capture "C:\path\to\browser-capture.json"
```

`doctor` and `discover` are read-only with respect to the active library. Reports, snapshots, and candidate downloads are written under this project's ignored `state/` and `quarantine/` directories unless another output directory is explicitly supplied. The legacy `dcsa-custodian` command name remains stable for compatibility; it does not define the agent's role.

When a public source rejects the direct HTTP crawler or requires rendered navigation, the Librarian may traverse the allowlisted section page by page in an approved browser. The browser produces a capture conforming to `schemas/browser-scan-page.schema.json`; `browser-import` validates its domains, rejects out-of-scope links, compares official document links with the manifest, and writes review candidates. It never downloads or publishes from the browser capture.

## Safety boundary

- Consumer and producer bots cannot publish active content.
- Discovery follows the configured domain/path allowlist, honors robots rules, limits crawl depth and response size, and uses a descriptive user agent.
- Browser fallback uses ordinary public navigation and does not disguise the client, defeat access controls, or reinterpret a failed `robots.txt` request as permission for a headless crawl.
- A missing or changed web document produces a review candidate. It is not silently added, deleted, superseded, or labeled current.
- The Librarian may inspect human-readable artifacts for parity and extraction validation; ordinary retrieval bots may not.
- Release promotion is intentionally not implemented in version 0.1. A broken library must first be recovered and a reviewed atomic-release design implemented.

## Scheduled acquisition and handoff

For watches with an expected publication, URL matching only identifies a lead.
Use `confirm-period --job <job> --period YYYY-MM --library <root> --receipt <review.json>`
after actual source review. Receipt fields: source_uri, source_artifact (relative
to the receipt directory), source_sha256, reviewed_by, reviewed_utc, issue_locator,
review_basis, issue_period_verified (true), and source_period (YYYY-MM). It retains
source evidence locally and binds the marker to that library and registry. An old
matching filename or legacy marker cannot suppress future polls. No source is
published by this confirmation.

In the shared workspace, EVIDENCE-REQUESTS.md and workflow_requests.py own the
public-source inbox. Missing sources route here; do not treat a request as approval
to bypass registry controls. Acquisition does not close the request: approved
release availability must be verified after Archivist review/publication.

`python custodian.py scan-status --library <root>` reads acquisition freshness
without network access. Scheduled jobs now write structured latest-run JSON beside
their readable reports, binding discovery to the library and source registry.
Missing records are unknown; partial coverage, verification failures, zero-document
results, changed registries and overdue runs are not clean checks. Skipped polls
require review of the original period evidence. Windows installs require tzdata
for daylight-saving-aware due times (declared in pyproject.toml); a repository-local
installation under ignored .runtime is supported by custodian.py.

The Windows/Unix wrappers download new or positively changed sources into quarantine and emit `.intake.json` packages. They accept both a bare job ID and `--job <id>`. `config/schedule.json` declares cadence; it does not install tasks. Archivist reviews packages and uses `build-candidate --intake-plan` before gated publication. See `../dcsa-archivist/agents/conductor.md` for the complete agent cycle. The historical `scripts/intake_voi.py` helper is not the general intake path.

## Acquiring DOHA decisions the library lacks

DOHA's CDN refuses the HTTP fetcher, so decisions are fetched through Chrome with
`doha-acquire`, from the URLs in `state/provenance/doha_not_in_library.jsonl` (written
by `doha-provenance`). Files and their `.intake.json` packages land in
`quarantine/doha-acquire/<run>/iscr-hearing-decisions/` and `.../doha-appeal-board-decisions/`;
nothing is written to the library. Needs `pip install playwright` and an installed Chrome.

```powershell
python custodian.py doha-acquire --limit 20                 # pilot
python custodian.py doha-acquire --run-dir quarantine\doha-acquire\<run>   # resume
```

Newest listings first, hearings before appeals within a year, one request every 4
seconds (`--delay`). Robots.txt is read through the browser and honoured; every URL
and final URL must sit under a registry source; a 200 response that is not a PDF is
refused; five refusals in a row stop the run. `--cdp-url http://127.0.0.1:9222`
attaches to a Chrome you started with `--remote-debugging-port=9222` if a launched
one is challenged.

## Quarantine keeps a download only until the library holds it

Quarantine is where a download waits for the Archivist's gated release, not a second
store. `quarantine-prune` removes a download once the published library holds exactly
its bytes, and keeps its `.intake.json` (the source record) with a `<file>.released.json`
marker beside it that names the library record. A download goes only when:

- its bytes hash to its package's `source_sha256`;
- a record in the library's `documents.jsonl` has that `source_sha256`, and its human
  file exists with the same size;
- for `doha-acquire`, the library's `DOHA_CURRENT_PATHS.jsonl` holds its case key, so the
  Archivist's `doha-intake-plan` counts it as held without reading the file;
- it and its package are older than `--grace-days` (default 7, the window in which Policy
  Watch finishes an interrupted run).

Everything else stays, however old, because an unreleased download is work waiting for
review. A downloading `scheduled-scan` prunes first and reports it as `quarantine_prune`;
a scan without `--download` changes nothing. A resumed `doha-acquire` run does not fetch
again a decision with a released marker for its bytes. The library is only read, and a
read-only file with another link is never made writable.

```powershell
python custodian.py quarantine-prune --library "<library>"                     # dry run
python custodian.py quarantine-prune --library "<library>" --apply --output plan.json
```

## Related projects

- **DCSA Archivist** (`adamsdarin/dcsa-archivist`) — reviews this project's intake packages, organizes, enriches and indexes the library, and stages approval-gated releases.
- **DCSA Comparison Bot** (`adamsdarin/dcsa-comparison-bot`) — reads this project's `candidates.jsonl` and a library manifest, and reports which document already held a new release changes and what changed, as proposals for human review. It closes the gap between "this URL is new" and "this is a newer edition of that". Nothing here imports from it.
- **DCSA Library Rebuilder** (`adamsdarin/dcsa-library-rebuilder`) — a standalone agent that rebuilds a DCSA Library into an empty destination and proves the result; the rebuilt copy is a one-time snapshot that only stays current through this project and the Archivist. Its census reads the official URLs this project's byte-verified provenance publishes, which is how a document classed `retained_bytes_only` becomes reacquirable from an official source.
