# Moved 2026-12-24 (size cap)

Moved word for word from HANDOFF.md to keep it under 100 lines (HANDOFF-PROTOCOL.md). Nothing was reworded or re-checked.

## From Log

2026-12-06 Claude - Owner: "commit the Librarian's scan snapshots and handoff". Committed the 32 `state/snapshots/` files the 2026-12-04 weekday runs left uncommitted (scanned 09:56 to 11:06 UTC) and the two 2026-12-05 lines below, with this line. The merged local branch `claude/policy-watch-more-sources` (`0858ec8`, contained in `origin/claude/pending-work-2026-11-09`, never on origin) and its worktree `.claude/worktrees/policy-watch-more-sources` are deleted at the owner's request. Not pushed.
2026-12-06 Claude - PR 17 (CI, ruff, Dependabot, tzdata message) brought up to date with main after PR 18 merged (owner: "Approve all", open-PR triage); only this file conflicted: main's text kept and the PR's 2026-11-09 entry folded into one line.
2026-12-05 Claude - Policy watch R39 merged (owner: "Yes, merge and push"): `claude/policy-watch-more-sources` merged with `origin/claude/pending-work-2026-11-09` (PR #20; HANDOFF conflict kept both entries), the checked-out branch fast-forwarded to it and pushed (`9b99a4a..0858ec8`). The uncommitted `state/snapshots/` changes from the 2026-12-04 runs were left as found (none overlapped the merge). 172 tests. Job `policy-watch-cyber` runs from fso-policy-watch's scheduled task `cyber-cui-watch`, weekdays about 03:22, first run 2026-12-07. Uncommitted: this line.
2026-12-05 Claude - Owner decided the `dcsa-personnel-vetting` question above: "Let the run triage the seven documents". PR 20 (`9b99a4a`) is in this checkout through `0858ec8`. No scan has run under `/Personnel-Vetting/` yet: the vetting snapshot is still `2026-12-02T18:10:01Z`, with 28 documents. So the next weekday NISP run is the first, and it quarantines the seven for triage. No config, state or quarantine changed. Uncommitted: this line and the Open Questions edit.
2026-12-04 Claude - Policy watch R39 (owner: "add all of them and ensure the pipeline is updated and tested", the candidates in fso-policy-watch `docs/SOURCE-CANDIDATES.md`; CMMC, candidate 1, is the separate `dodcio-cmmc` work). Branch `claude/policy-watch-more-sources` (worktree `.claude/worktrees/policy-watch-more-sources`), not merged into the checked-out branch. (1) Code: two scope options in `listings.scope_decision`: `extensions` (keep only documents whose address ends in one of those file types; applied to link and issuance sources, not feeds or forms) and `exclude_scope` (another scope, named; `discovery.resolve_scopes` fills it in on a copy; a document that scope covers is left to it); 3 tests; `references/discovery.md`. (2) Registry: 20 sources and 7 scopes. WHS `dod-issuances-{dodi,dodd,dodm}-cyber` (scope `dod-cyber`: DoDI 8510.01, 8582.01, DoDD 8140.01, DoDM 8140.03 and subjects saying cybersecurity or defense industrial base; `exclude_scope` `dod-security`, so DoDI 8500.01 and 5205.13 stay with the existing sources; DoDI 5000.60 excluded), kept apart from `dod-security` so newly covered issuances were baselined, not reported as new. Job `policy-watch-cyber` (new, task `cyber-cui-watch`): `dpcap-rfo-deviations` (FAR-overhaul DFARS deviations for Parts 204, 239, 240 and 52, PDFs only), `dpcap-class-deviations` (security subjects only, triaged), `dpc-cyber-safeguarding`, `dodcui-policy-memoranda`, `dodcui-whats-new`, `nsa-media-destruction-epl`, `nist-sp800-171-family` and `nist-sp800-88` (PDFs only, `verify_known` false: nvlpubs answers HEAD with 404), `dodcio-library`, three `cdse-job-aids-*`, `omb-memoranda` (security subjects, triaged), `dc3-dcise`. Job `policy-watch-nisp` gained `federal-register-far-overhaul` (final rules, 48 CFR Parts 40 and 240), `ecfr-48-far-overhaul` (Part 40 only: eCFR has no Part 240 yet and a part with no versions fails the source), `federal-register-circia` (6 CFR 226) and `federal-register-executive-orders` (seven phrase queries, triaged); `policy-watch-dod` gained the three cyber sources. The two DCSA CUI sources point at the pages DCSA moved them to (they had been reading the parent page and finding nothing) and leave out the strategic plan. (3) Baselines: `discover --library` (no download) over the 23 sources, then `scheduled-scan --job policy-watch-cyber`: 270 documents seen, 203 listed before the watch, 66 already in the library, none new, none errored. `config/catalog_exclusions.json`: CDSE's insider-threat implementation guide job aid, whose address answers 404 (the library holds the file by name, so each scan tried to fetch it and failed the source); remove the entry when CDSE fixes the link. Archivist filing rules and the Policy watch side are on their own branches of the same name. 172 tests pass. Not pushed.
2026-12-04 Claude - Policy watch CMMC watch (owner: "add this link to a new monitored link and a new scheduled task similar to the other policy watch tasks", "Use the CMMC page"). Source `dodcio-cmmc` (https://dodcio.defense.gov/CMMC/ and the pages one link below it under /CMMC/; hosts dodcio.defense.gov and dowcio.war.gov; watch_from_baseline), scope `dod-cio-cmmc` (excludes only the site-wide "Strategic Plan" link), job `policy-watch-cmmc` (task `cmmc-watch` in fso-policy-watch, weekdays 04:56, first run 2026-12-07), discovery.md. `preflight --source dodcio-cmmc`: 7 pages, 12 documents (the FAQ linked on both hosts), 1 out of scope, nothing written. 169 tests pass (`PYTHONPATH=src`). Committed on the checked-out `claude/pending-work-2026-11-09`, with the scheduled runs' uncommitted handoff lines of 2026-12-03 and 12-04; not pushed. The run snapshots (`state/snapshots/`) stay uncommitted, as found.
2026-12-04 Claude - DCSA renamed its Background Investigations section to Personnel Vetting again; every `/Background-Investigations/` address is now DCSA's 404 page (built-in browser), which is why `dcsa-personnel-vetting` was not read on 12-03 and 12-04. `config/source_registry.json`: the source now starts at `https://www.dcsa.mil/Personnel-Vetting/` with crawl prefix `/Personnel-Vetting/` (title "Personnel Vetting" in the browser; the Security & HR hub under it, title "Background Investigations for Security & HR Professionals", also loads); id, depth, page cap and `watch_from_baseline` unchanged; note rewritten without the retired path. `preflight` on the edited registry: reachable, 32 pages, 35 documents (the 12-02 snapshot had 28; the 7 extra are in Open Questions). No snapshot or state changed. 169 tests pass (`PYTHONPATH=src python -m unittest discover -s tests`). Branch `claude/personnel-vetting-source` from `origin/claude/pending-work-2026-11-09` `7b179ea`, in worktree `.claude/worktrees/personnel-vetting-source`; PR into `claude/pending-work-2026-11-09`, the branch the scheduled runs read in the main checkout (left as found: its uncommitted HANDOFF lines and snapshots belong to the scheduled runs). fso-policy-watch PR 1 moves its "Personnel vetting" listing the same way. Merging is the owner's.
2026-12-04 Claude - Scheduled task `nisp-policy-watch` (about 05:06): gates 0 to 2 passed; `scheduled-scan --job policy-watch-nisp --download` (run `20261204T110615Z`): exit 1, INCOMPLETE (`dcsa-personnel-vetting` start page HTTP 404). `dcsa-niss-isls` reported 32 new addresses and quarantined 19 files: 16 are byte-identical to library files (relinked, not new); held: ISL 2026-01 revised copy (`policy-intake-plan` failed text parity on page 3, no plan written), `Self_Inspection_Handbook_NISP_print.pdf` and the USI001504-26 letter (not ISLs; no plan run). No release, no exclusion, nothing deleted. Uncommitted: this line and the snapshots.
2026-12-04 Claude - Scheduled task `forms-watch` (about 04:49): gates 0 to 2 passed; `scheduled-scan --job policy-watch-forms --download` (run `20261204T104904Z`): exit 0, all 7 form listings read, none errored, 24 documents seen (19 `listed_before_watch`, 5 detect-only), nothing new or changed, nothing downloaded. No release. Uncommitted: this line and the snapshots.
2026-12-04 Claude - Scheduled task `pac-pmo-watch` (about 04:37): gates 0 to 2 passed; `scheduled-scan --job policy-watch-pac-pmo --download` (run `20261204T103759Z`): exit 0, the Trusted Workforce page read, `sources_errored` empty, the same 7 files (6 `listed_before_watch`, 1 known), nothing new or changed, nothing downloaded; the 7 files are not probed (registry decision). No release. Uncommitted: this line and the `tw2-performance` snapshot.
2026-12-04 Claude - Scheduled task `odni-policy-watch-2` (about 04:15): gates passed; `scheduled-scan --job policy-watch-odni --download` (run `20261204T101533Z`): exit 0, all three ODNI sources scanned, none errored, 23 documents seen (22 `listed_before_watch`, 1 known), 4 unverified, nothing downloaded. No release. The 2026-12-03 held sets (`20261203T123349Z`, `20261203T155635Z`) are untouched; the `tmstv` and duplicate decisions stay open. Uncommitted: this line and the snapshots.
2026-12-04 Claude - Scheduled task `oversight-report-watch` (about 04:05): gates 0 to 2 passed (fso-policy-watch 32 of 32; no `custodian.py` running). `scheduled-scan --job policy-watch-oversight --download` (run `20261204T100532Z`): exit 1, INCOMPLETE, no findings. `gao-reports` read (1 in scope, `listed_before_watch`); `opm-chcoc-memos` reachable with 0 of 10 in scope, listed as errored for that reason (open decision `opm-zero-in-scope`). DoD IG browser capture `state/captures/dodig-reports-20261204.json` (run `20261204T100613Z-browser`): one new report, DOWIG-2027-033, not on a watched subject, not fetched. Nothing quarantined, kept, discarded or held; no release. Reported to the morning summary (claim: WAIT). Uncommitted: this line, the capture and snapshots.
2026-12-04 Claude - Scheduled task `dod-issuance-watch-2` (about 03:56): gates passed; `scheduled-scan --job policy-watch-dod --download` (run `20261204T095618Z`): exit 0, all four WHS listings read, 114 in-scope documents (106 `listed_before_watch`, 8 known), nothing new or changed, nothing downloaded. No release. Uncommitted: this line and the snapshots.
2026-12-03 Claude - Scheduled task `nisp-policy-watch`, second firing the same day (about 11:37). Gates 0 to 2 passed. `scheduled-scan --job policy-watch-nisp --download` (run `20261203T173805Z`): exit 1, INCOMPLETE. `dcsa-personnel-vetting` not read (`preflight` HTTP 404; in a browser, `/Background-Investigations/` and its Security-HR child both 404), which is not 'no changes'. The other 12 sources: no findings; 524 documents seen, nothing downloaded or quarantined. No release. Uncommitted: this line and the snapshots.
2026-12-03 Claude - Policy watch task `forms-watch`: `scheduled-scan --job policy-watch-forms`, run `20261203T173449Z`, exit 0, 7 sources, no changes, nothing quarantined. Only state snapshots and reports were refreshed (uncommitted).
2026-12-03 Claude - Scheduled task `pac-pmo-watch`, second firing the same day (about 11:32). Gates 0 to 2 passed (fso-policy-watch 28 of 28; no `custodian.py` running before the scan). `scheduled-scan --job policy-watch-pac-pmo --download` (run `20261203T173245Z`): exit 0, the Trusted Workforce page read, `sources_errored` empty: 7 documents seen (6 `listed_before_watch`, 1 known), nothing new or changed, nothing downloaded; `tw2-performance` not probed by registry decision, so a replaced file under the same address would not be seen. No release. Uncommitted: this line and the `tw2-performance` snapshot.
2026-12-03 Claude - Scheduled task `odni-policy-watch-2`, third firing the same day (about 09:55). Gates 0 to 2 passed (fso-policy-watch 28 of 28; job `policy-watch-odni` declared with its three sources; no `custodian.py` running at the start or just before the scan). `scheduled-scan --job policy-watch-odni --download` (run `20261203T155635Z`): exit 3, all three pages read, `sources_errored` empty, `odni-ncsc-resources` not probed by registry decision: 23 documents seen, 18 `listed_before_watch`, 1 known, 4 `new_to_snapshot`, 4 downloaded to `quarantine\20261203T155635Z\odni-icd-policies`. The SAME FALSE POSITIVE as run `20261203T123349Z`: `tmstv` moved again within the day (1796227970 to 1796306903), download ids 13202, 13205, 13208, 14340 unchanged, and the four files are byte-identical (SHA-256) to the morning's held copies (ICD-124, ICD-711, ICD-712, NEPA-Procedures-final-signed). So the number changes more than once a day and this re-flags on most runs. Both sets HELD in quarantine: not sent to the Archivist, not excluded, not deleted. No code or config changed. Reported into fso-policy-watch's morning summary (held, two decisions for this repository: key ODNI download links without `tmstv`; what to do with the two held sets). Uncommitted: this line and the three `odni-*` snapshots.
2026-12-03 Claude - Scheduled task `oversight-report-watch`, second firing the same day (about 09:50). Gates 0 to 2 passed (fso-policy-watch 28 of 28; job `policy-watch-oversight` declared; no `custodian.py` running). `scheduled-scan --job policy-watch-oversight --download` (run `20261203T155347Z`): exit 1, INCOMPLETE, no findings, nothing downloaded. `gao-reports` read clean: 1 in scope (GAO-27-108433, `listed_before_watch`), 24 out of scope; the other baseline report has rolled off the 25-item feed. `opm-chcoc-memos`: page read (`preflight`: reachable, 10 listed, all out of scope, 0 in scope); the runner lists it as errored through `not source.get('documents_seen')` (`runner.py` line 307), so with the one baseline memo gone this job exits 1 on every run until an in-scope memo is listed. Not a network fault; not fixed here (unattended run, no code or config changed); put to the owner as a decision in the morning summary. DoD IG: page 1 read in the built-in browser, the same 10 items as `state/captures/dodig-reports-20261203.json`, none on a watched subject, so no new capture or `browser-import`. Nothing quarantined, kept, discarded or held; no release. Uncommitted: this line and the `gao-reports` and `opm-chcoc-memos` snapshots.
2026-12-03 Claude - Scheduled task `dod-issuance-watch-2` (WHS), second firing the same day (about 09:48). Gates 0 to 2 passed (fso-policy-watch 28 of 28; job `policy-watch-dod` declared with the four WHS listing sources; no `custodian.py` running). `scheduled-scan --job policy-watch-dod --download` (run `20261203T154926Z`): exit 0, all four listings read, none errored, none not probed: 114 in-scope issuances seen (106 `listed_before_watch`, 8 known), nothing new or changed, none unverified, nothing downloaded. Nothing quarantined, no release, no record entry, no email (reported into fso-policy-watch's morning summary). Uncommitted: this line and the four `dod-issuances-*` snapshots.
2026-12-03 Claude - Scheduled task `nisp-policy-watch` (set for 05:05, fired about 06:47). Gates 0 to 2 passed (fso-policy-watch 18 of 18; job `policy-watch-nisp` declared with its 13 sources; no `custodian.py` running; other sessions' uncommitted changes left as found). `scheduled-scan --job policy-watch-nisp --download` (run `20261203T125119Z`): exit 1, INCOMPLETE, with two detection-only findings. 524 documents seen, 468 `listed_before_watch`, 54 detection only, 2 excluded, 2 changed, nothing new, nothing downloaded. (1) NOT CLEARED, and not "no changes": `dcsa-personnel-vetting` could not be read; `preflight` gets HTTP 404 for its start page `/Background-Investigations/Background-Investigations-for-Security-HR-Professionals/` (the watch item from 12-02; not checked in a browser here, so whether DCSA removed the page or only refuses the crawler is unknown). Its snapshot is still the 12-02 one. (2) eCFR amendment dates moved, detection only: `22 CFR 121` (versioner API: § 121.1 amended 2026-12-01; earlier 2026-11-20) and `15 CFR 774` (Supplement No. 1, amendment date 2026-11-20 with a new issue dated 2026-12-01). No text arrived to take in: `federal-register-export` returned nothing new (its newest is FR 2026-23999 of 11-25), and the Federal Register API, asked by CFR part from 2026-11-15, lists no document for 22 CFR 121 and only FR 2026-23529 (11-19, already `listed_before_watch` in the 12-02 baseline, so it will never be offered as new) for 15 CFR 774. The snapshots now hold the new eCFR fingerprints, so these two will not flag again; a rule that appears later in the Federal Register source will be found as new. Nothing quarantined, no release, no record entry, no email (no document on hold, no gate failed after GATE 2). Uncommitted: this line and this job's `state/snapshots/` files.
2026-12-03 Claude - Scheduled task `pac-pmo-watch` (set for 04:37, fired about 06:40). Gates 0 to 2 passed (fso-policy-watch 18 of 18; job `policy-watch-pac-pmo` declared with `tw2-performance`; no `custodian.py` running at the start or just before the scan; other sessions' uncommitted changes left as found). `scheduled-scan --job policy-watch-pac-pmo --download` (run `20261203T124625Z`): exit 0, `tw2-performance` read with no errors: the same 7 files (6 `listed_before_watch`, 1 known), none added, removed or changed, nothing downloaded, so the browser fallback was not needed. The source is listed under `sources_not_probed` (assets.performance.gov, robots.txt 403, `"verify_known": false`): the 7 files' bytes are not compared, so a file replaced under an unchanged address would not be caught. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the `tw2-performance` snapshot.
2026-12-03 Claude - Scheduled task `odni-policy-watch-2`, second firing the same day (about 06:30). Gates 0 to 2 passed; no `custodian.py` running this time. `scheduled-scan --job policy-watch-odni --download` (run `20261203T123349Z`): exit 3, all three pages read, `sources_errored` empty, `odni-ncsc-resources` not probed by registry decision: 23 documents seen, 18 `listed_before_watch`, 1 known, 4 `new_to_snapshot`, 4 downloaded to `quarantine\20261203T123349Z\odni-icd-policies` (ICD-124.pdf, ICD-711.pdf, ICD-712.pdf, NEPA-Procedures-final-signed.pdf, each with `.intake.json`). FALSE POSITIVE: `odni-icd-policies` keys each document by its full address, and odni.gov appends a cache number, `/download/<id>/?tmstv=<number>`, which changed from 1796149521 (committed snapshot) to 1796227970; the ids (13208, 13202, 13205, 14340) and titles are the baseline's, and the files' Last-Modified dates are 2026-05-07 and 2026-10-14. The four are HELD in quarantine: not sent to the Archivist, not excluded, not deleted. Open, the owner's to ask for (emailed "Policy watch (ODNI) - 2026-12-03 - held"): drop `tmstv` when keying ODNI `/download/<id>/` links (discovery, with a test); until then every change of the number re-flags and re-downloads the same four, and their baseline status is lost in the snapshot (now `new`, no longer `listed_before_watch`). No code or config changed. Uncommitted: this line and the three `odni-*` snapshots.
2026-12-03 Claude - Scheduled task `odni-policy-watch-2` (set for 04:14, fired about 06:20). Gates 0 to 2 passed (job `policy-watch-odni` declared with its three sources; fso-policy-watch 18 of 18). No scan was run: the re-check just before `scheduled-scan --job policy-watch-odni` found `scheduled-scan --job policy-watch-forms` already running (another task's session), so this run stopped on the one-heavy-job rule and left it alone. ODNI was not read today; this is not "no changes". Last clean ODNI scan: `20261202T151910Z`. Nothing quarantined, no state written, no email. Uncommitted: this line.
2026-12-03 Claude - Scheduled task `oversight-report-watch` (set for 04:04, fired about 06:06). Gates 0 to 2 passed (fso-policy-watch 18 of 18; job `policy-watch-oversight` declared; other sessions' uncommitted changes left as found). `scheduled-scan --job policy-watch-oversight --download` (run `20261203T121055Z`): exit 1, INCOMPLETE, no findings. Both sources were read (`status: ok`, no `verification_errors`, no unverified documents): `gao-reports` 2 in scope (both `listed_before_watch`), 23 out of scope, nothing new or changed; `opm-chcoc-memos` 0 in scope, 10 out of scope. The runner lists `opm-chcoc-memos` as errored only because the one memo in its baseline (protections against retaliation ... suitability processes, `listed_before_watch`, never in the library or the record) is no longer on OPM's latest-memos page (`removed_urls_since_previous_scan`); that page shows only the newest memos, so it rolled off. Not a network fault, and nothing to record as "no longer listed" since the document was never held. DoD IG: page 1 of dodig.mil/reports.html/ read in the built-in browser; 10 reports, one new since `dodig-reports-20261202.json` (Management Advisory on Army prepositioned equipment in the Philippines, DOWIG-2027-035), none naming a watched subject, so none fetched; saved as `state/captures/dodig-reports-20261203.json` and imported with `browser-import` (run `20261203T121727Z-browser`: 1 page accepted, 0 document links). Nothing quarantined, kept, discarded or held; no release; no record entry; no email (no gate stopped the run and nothing is held). Open: a baseline-only memo leaving a newest-N listing makes the job exit 1 once; worth deciding in `runner.py` whether a removed URL that was never fetched should count as errored. Uncommitted: this line and the `gao-reports`, `opm-chcoc-memos` and `browser-dodig-reports` snapshots.
2026-12-03 Claude - Scheduled task `isoo-watch` (set for 04:27, fired about 06:10). Gates 0 to 2 passed (fso-policy-watch 18 of 18; job `policy-watch-isoo` declared with `isoo-notices` and `isoo-nisppac`). `scheduled-scan --job policy-watch-isoo --download` (run `20261203T121351Z`): exit 0, both pages read, none errored, none not probed: 105 documents seen, all `listed_before_watch`, nothing new or changed, none unverified, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line.
2026-12-03 Claude - Scheduled task `dod-issuance-watch-2` (WHS; set for 03:55, fired about 05:58). Gates 0 to 2 passed (fso-policy-watch 18 of 18; job `policy-watch-dod` declared with the four WHS listing sources). `scheduled-scan --job policy-watch-dod --download` (run `20261203T120044Z`): exit 0, all four listings read, none errored, none not probed: 114 in-scope issuances seen (106 `listed_before_watch`, 8 known), nothing new or changed, none unverified, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line.
2026-12-02 Claude - Policy watch R36 (owner: the CFRs relevant to security, acquisition and export control; "FAR and DFARS, every one"; "All ITAR and EAR parts"), uncommitted on `claude/pending-work-2026-11-09`. (1) `discovery.py`: an `ecfr_versions` source may also name `subparts` and `sections`, read through the versioner API's `subpart=` and `section=` filters (checked live: FAR 52.204-21 has 4 versions, all of Part 52 1,000); a part keeps its old URL, text and key, so existing snapshots still match. New test in `tests/test_listings.py`; all tests pass. (2) Eight new sources, each its own so its first scan is a baseline: `ecfr-32-security` (155, 170, 236), `ecfr-5-vetting` (731, 732, 1400), `ecfr-48-acquisition` (Subparts 4.4, 204.73, 204.75; 52.204-2, 52.204-21, 252.204-7012/-7019/-7020/-7021), `ecfr-22-itar` (120 to 130), `ecfr-15-ear` (the 24 parts eCFR holds in 730 to 774), and `federal-register-security-parts`, `federal-register-acquisition` (every FAR and DFARS proposed rule by CFR part range 1-53 and 201-253, untriaged; final rules for the watched subparts and clauses) and `federal-register-export` (ITAR and EAR rules by part range), all added to job `policy-watch-nisp`. The three new Federal Register sources have `verify_known: false` (a published rule never changes; the job's scan fell from about 11 minutes to 209 seconds). The 12:07 NISP run took their baselines and exited 0 (552 documents seen, nothing downloaded). (3) `dcsa-personnel-vetting` now starts at `/Background-Investigations/Background-Investigations-for-Security-HR-Professionals/`: the section page itself went 404 about 12:30 (in a browser too), its children still load in a browser, but dcsa.mil was then also answering 404 to the Librarian for the hub, so the 12:35 manual scan exited 1 on that source; check the next run.
2026-12-02 Claude - Scheduled task `nisp-policy-watch`, fifth firing the same day (about 12:07), the first with the eight R36 sources. Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-nisp` declared with 13 sources: the five earlier ones plus `ecfr-32-security`, `ecfr-5-vetting`, `ecfr-48-acquisition`, `ecfr-22-itar`, `ecfr-15-ear`, `federal-register-security-parts`, `federal-register-acquisition`, `federal-register-export`). `scheduled-scan --job policy-watch-nisp --download` (run `20261202T181001Z`, a little over ten minutes): exit 0. All 13 sources scanned, none errored, none not probed: 552 documents seen, 491 `listed_before_watch` (the new sources' first baseline), 54 detection only, 3 known, 4 excluded from scope (the 4 `unverified`), nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. The uncommitted `config/schedule.json`, `config/source_registry.json`, `discovery.py` and `tests/test_listings.py` changes in the checkout are another session's and were left as found. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Owner, after the afpims ISL files proved inaccessible even on a machine with DoD certificates: "just skip it b/c they're inaccessible", then "Yes, skip and re-run". All uncommitted on `claude/pending-work-2026-11-09`: (1) `dcsa-niss-isls` no longer allows `dcsa.dod.afpims.mil` (allowed: `dcsa.mil`, `open.defense.gov`); its note records why and that an ISL linked only there is not noticed. The pre-redesign ISL files under `www.dcsa.mil/Portals/91/Documents/CTP/tools/` still answered (HEAD, PDF) on 2026-12-02, but NISP Resources no longer links them. (2) `exclude` recorded `.../pv/GovHRSec/FINs/FY09/fin-9-06.pdf` (404), decided by the owner in chat. (3) `discovery.py`: `unverified_documents` leaves out documents never probed by design (`excluded_from_scope`, `detect_only`); before this, every recorded exclusion failed its source on each scan after the baseline, which hit all three DCSA sources through the excluded Strategic Execution Plan in DCSA's footer (and would hit the VOI watch's `dcsa-nisp-tools` the same way). New test in `tests/test_schedule.py`, failing on the old code; 168 tests pass. The next `policy-watch-nisp` run exited 0 (line below).
2026-12-02 Claude - Scheduled task `nisp-policy-watch`, fourth firing the same day (about 10:55). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-nisp` declared with its five sources). `scheduled-scan --job policy-watch-nisp --download` (run `20261202T165757Z`): exit 0, the first clean exit for this job. All five sources scanned, `sources_errored` empty, none not probed: 140 documents seen, 129 `listed_before_watch`, 3 known, 4 detection only, 4 excluded from scope, nothing new or changed, nothing downloaded. The count still shows 4 `unverified`, the same number as the excluded documents, and they no longer fail their source; the uncommitted `runner.py` / `discovery.py` / registry / exclusions changes in the checkout are another session's and were left as found (this run changed no code or config). Still true from the 10:45 line: `dcsa-niss-isls` no longer reads `dcsa.dod.afpims.mil`, so an ISL linked only there would not be seen. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Scheduled task `nisp-policy-watch`, third firing the same day (about 10:45). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-nisp` declared with its five sources). The checkout held changes another session made minutes earlier (notes say owner, in chat; left as found): `dcsa-niss-isls` no longer allows `dcsa.dod.afpims.mil` (registry edited 10:38), and `fin-9-06.pdf` is a recorded exclusion (10:41). `scheduled-scan --job policy-watch-nisp --download` (run `20261202T164552Z`): exit 1, INCOMPLETE, no findings. All five sources' pages were read (`status: ok`, no `verification_errors`): 140 documents seen, 129 `listed_before_watch`, 3 known, 4 detection only, nothing new or changed, nothing downloaded. `dcsa-niss-isls` reports 32 addresses "removed since previous scan" and now sees 2 documents instead of 34: that is the registry dropping the afpims host, NOT DCSA unlisting anything (the ISLs 2026-01, 2024-02 and 2021-02 are among the 32 and are simply no longer read). `ecfr-amendments` and `federal-register-api` completed clean. The three DCSA sources are listed as errored only because documents that are recorded exclusions still count as `unverified_documents`: `DCSA Strategic Execution Plan.pdf` (excluded earlier, linked from all three pages, answered the probe with no ETag, date or size this run) and `fin-9-06.pdf` (404, `dcsa-personnel-vetting` only). No in-scope document was unverified. So the exclusion of `fin-9-06.pdf` did not end the exit 1: `runner.py` fails a source for an unverified document even when that document is excluded from scope. Not fixed here (unattended run, no code or config changed; the same kind of change as the `sources_not_probed` fix above, the owner's to ask for). Until then this job exits 1 on every run with nothing wrong in scope. Nothing quarantined, no release, no record entry, no email (nothing held, no gate failed after GATE 2). Uncommitted: this line and the five snapshots.
2026-12-02 Claude - Owner: "Yes, repoint them", with Policy watch owning the ISL page. `config/source_registry.json`, uncommitted: `dcsa-niss-isls` now reads `.../NISP-Tools-Resources/NISP-Resources/` (allowed domains `dcsa.mil`, `dcsa.dod.afpims.mil`, `open.defense.gov`, because that page links the ISL PDFs on DoD's own hosts) and gains `watch_from_baseline: true`, so its first scan of the new page records a baseline instead of quarantining all 34 listed documents; `dcsa-personnel-vetting` now reads `/Background-Investigations/` (crawl prefix changed with it). Both checked with `preflight` on a trial registry first. The VOI watch's `dcsa-nisp-tools` also reads NISP Resources but its job expects only the VOI and downloads only that, so it was left unchanged. fso-policy-watch's `dcsa` office gained the same two hosts. Open from the first full scan (line below): the certificate on `dcsa.dod.afpims.mil` and the dead `fin-9-06.pdf`.
2026-12-02 Claude - Scheduled task `nisp-policy-watch`, second firing the same day (about 09:50). Gates 0 to 2 passed for the first time: another session repointed `dcsa-niss-isls` (NISP Resources) and `dcsa-personnel-vetting` (`/Background-Investigations/`) in `config/source_registry.json` today (its notes say owner; still uncommitted, left as found), and `preflight` reads both (1 page, 34 documents; 33 pages, 28 documents). Step 1 checks passed (fso-policy-watch 16 of 16). `scheduled-scan --job policy-watch-nisp --download` (run `20261202T155701Z`): exit 1, INCOMPLETE, no findings. All five sources' pages were read (`status: ok`): 172 documents seen, 149 `listed_before_watch` (this job's first baseline), 16 known, 4 detection only, 3 out of scope, nothing new or changed, nothing downloaded. Not cleared, and not "no changes": (1) `dcsa-niss-isls`: 32 of its documents, the ISLs among them (2026-01, 2024-02, 2021-02), are linked on `dcsa.dod.afpims.mil`, whose robots.txt Python cannot read (`CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`), so the client refused to request any of them. This will repeat every run, and a new ISL on that host could be listed but not downloaded, until the host's certificate chain is trusted by this Python or the owner decides otherwise; not worked around here (no client or trust change in an unattended run). (2) `dcsa-personnel-vetting`: one dead link, `.../pv/GovHRSec/FINs/FY09/fin-9-06.pdf` (404), which will also repeat until it is recorded as an exclusion or DCSA fixes it. `dcsa-ncso`, `ecfr-amendments` and `federal-register-api` completed clean. Nothing quarantined, no release, no record entry, no email (nothing held, no gate failed after GATE 2). Uncommitted: this line and the five snapshots.
2026-12-02 Claude - Two fixes the owner asked for during the Policy watch end-to-end test (fso-policy-watch session), both uncommitted on `claude/pending-work-2026-11-09`. (1) `src/library_custodian/runner.py`: a source whose known documents are not probed by registry decision (`known_documents_verified: false`, i.e. `"verify_known": false` or detection-only) no longer counts as errored for its `unverified_documents`; the summary lists it under `sources_not_probed` and the text report says "Listing only (known files not probed, by registry decision)". Unverified documents still fail a source that was meant to be probed. This ends `pac-pmo-watch` exiting 1 on every run after its baseline (owner: "fix the PAC PMO runner issue too"); its next run exited 0. Three new tests in `tests/test_schedule.py` (an opted-out source is not failed; it still reports a new document; a probed source whose files give no fingerprint still fails), all three failing on the old runner; 167 tests pass. (2) `config/source_registry.json`: `odni-ncsc-resources` gets `"verify_known": false` with a `verify_known_note` (owner: "fix the NCSC verify_known setting too"): odni.gov answers a HEAD on its `/download/<id>/` links with no ETag, Last-Modified or Content-Length, so that source was incomplete on every run after its baseline. The next `policy-watch-odni` run exited 0. The earlier SecEA "incomplete" was one-off (its committed snapshot predates fingerprints). Still open: `dcsa-niss-isls` and `dcsa-personnel-vetting` return 404 (line below); `gsa-forms-library` timed out once (09:11) and read clean on the retry.
2026-12-02 Claude - Scheduled task `nisp-policy-watch`, first firing (about 09:25). Gates 0 and 1 passed; the step 1 checks passed (fso-policy-watch 16 of 16) and job `policy-watch-nisp` is declared with eCFR through the versioner API and the eight fixed Federal Register searches. STOPPED AT GATE 2: two of the job's five sources name addresses DCSA retired on 2026-11-30, and `preflight` now gets HTTP 404 for both: `dcsa-niss-isls` (`/Systems-Applications/National-Industrial-Security-System-NISS/`) and `dcsa-personnel-vetting` (`/Personnel-Vetting/`), so there is no working source for DCSA personnel vetting (REQUIREMENTS.md L7) or the ISLs. `dcsa-ncso` answers (1 page, 3 documents). No scan was run, so no baseline exists for this job; nothing quarantined, no release, no record entry, no email (the task file emails only for a hold or a gate after GATE 2). Not fixed here (unattended run, no registry change): the replacement pages named in the 2026-12-01 line below (`.../NISP-Tools-Resources/NISP-Resources/` and `/Background-Investigations/`) need the owner's go-ahead, a registry edit and a re-check; the ISL page sits under the NISP Tools hub that the VOI watch already reads, so decide which job owns it. Until then this task stops here every weekday. The uncommitted `runner.py` / `tests/test_schedule.py` / `config/source_registry.json` changes by another session were left as found. Uncommitted: this line.
2026-12-02 Claude - Scheduled task `odni-policy-watch` (app task `odni-policy-watch-2`), third firing the same day (about 09:15). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-odni` declared with its three sources; the uncommitted `runner.py` / `tests/test_schedule.py` / `config/source_registry.json` changes by another session were left as found). `scheduled-scan --job policy-watch-odni --download` (run `20261202T151910Z`): exit 0, the first clean exit for this job. All three pages read, no source errored: 23 documents seen, 22 `listed_before_watch`, 1 known, nothing new, changed or removed, nothing downloaded. `odni-ncsc-resources` is now listed under `sources_not_probed` (its `"verify_known": false`, owner 2026-12-02): its page was read, but its 4 in-scope `/download/<id>/` files are not compared, so a file replaced under an unchanged address would not be caught. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Scheduled task `forms-watch`, fourth firing the same day (about 09:08). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-forms` declared; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-forms --download` (run `20261202T151114Z`): exit 1, INCOMPLETE, because `gsa-forms-library` timed out (`TimeoutError: The read operation timed out`); the other six sources read clean. `preflight --source gsa-forms-library` then answered (7 pages, 6 watched forms), so the job was run once more (run `20261202T151328Z`): exit 0, all 7 sources read with no errors, none not probed, the same 24 watched forms (19 `listed_before_watch`, 5 detection only), nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Scheduled task `odni-policy-watch` (app task `odni-policy-watch-2`), second firing the same day (about 09:00). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-odni` declared with its three sources; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-odni --download` (run `20261202T150345Z`): exit 1, INCOMPLETE, no findings. All three pages were read (`status: ok`, no `verification_errors`): 23 documents seen, 22 `listed_before_watch`, 1 known, nothing new, changed or removed, nothing downloaded. `odni-secea-personnel-vetting-policy` (14 documents), errored on the 08:10 run, completed clean this time, and `odni-icd-policies` (5 in scope, 109 out) was clean again. This time the runner lists `odni-ncsc-resources` as errored: its 4 in-scope `/download/<id>/` documents (6611, 6614, 6620, 6623) are `unverified` (listed, no hash or headers recorded), although the report says `known_documents_verified: true`; so that source is not cleared, and this is not a finding of "no changes" for it. Nothing quarantined, no release, no record entry, no email (no gate stopped the run and nothing is held). Open: the unverified set moved from one ODNI source to another between two runs the same morning with no page change, so it looks like a baseline-only source's listed documents counting as errored rather than a network fault; worth a look in `runner.py` / discovery before relying on exit codes for this job. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Scheduled task `forms-watch`, third firing the same day (about 08:43). Gates 0 to 2 passed (fso-policy-watch 16 of 16; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-forms --download` (run `20261202T144419Z`): exit 0, all 7 sources read with no errors, none not probed, the same 24 watched forms (19 `listed_before_watch`, 5 detection only), nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line.
2026-12-02 Claude - Scheduled task `forms-watch`, second firing the same day (about 09:35). Gates 0 to 2 passed (fso-policy-watch 16 of 16; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-forms --download` (run `20261202T143817Z`): exit 0, all 7 sources read with no errors, none not probed, the same 24 watched forms (19 `listed_before_watch`, 5 detection only), nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line.
2026-12-02 Claude - Scheduled task `odni-policy-watch` (app task `odni-policy-watch-2`, about 08:10). Gates 0 to 2 passed (fso-policy-watch 16 of 16; job `policy-watch-odni` declared with its three sources; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-odni --download` (run `20261202T131449Z`): exit 1, INCOMPLETE. All three pages were read (`status: ok`, no `verification_errors`): 23 documents seen, 22 `listed_before_watch`, 1 known, nothing new, changed or removed, nothing downloaded. The runner lists `odni-secea-personnel-vetting-policy` (archive.dni.gov) as errored only because the 14 documents of its baseline, recorded on this run, are `unverified` (listed, not fetched or compared); so that source is not cleared, and this is not a finding of "no changes" for it. `odni-icd-policies` (5 in scope, 109 out) and `odni-ncsc-resources` (4 in scope, 58 out) completed clean. Nothing quarantined, no release, no record entry, no email (no gate stopped the run and nothing is held). Open: whether a baseline-only source with unverified documents should count as errored; the next run shows whether it clears by itself. Uncommitted: this line and the snapshots.
2026-12-02 Claude - Scheduled task `oversight-report-watch`, third firing the same day (about 08:05). Gates 0 to 2 passed (fso-policy-watch 16 of 16; the uncommitted `runner.py` / `tests/test_schedule.py` change by another session was left as found). `scheduled-scan --job policy-watch-oversight --download` (run `20261202T130754Z`): exit 0, `gao-reports` and `opm-chcoc-memos` read with no errors, the same 3 documents `listed_before_watch`, nothing new or changed, nothing downloaded. DoD IG: page 1 of dodig.mil/reports.html/ read in the built-in browser; the same 10 report links as `state/captures/dodig-reports-20261202.json`, none naming a watched subject, so none fetched and no new capture or `browser-import`. Nothing quarantined, kept, discarded or held; no release; no record entry; no email. Uncommitted: this line.
2026-12-02 Claude - Scheduled task `pac-pmo-watch`, third firing the same day (about 08:00). Gates 0 to 2 passed (fso-policy-watch 16 of 16). The checkout held an uncommitted change by another session to `src/library_custodian/runner.py` and `tests/test_schedule.py` (a source with `"verify_known": false` whose page was read is listed as `sources_not_probed` instead of errored); this run did not write it, ran `tests.test_schedule` on it (34 pass) and scanned with it as found. `scheduled-scan --job policy-watch-pac-pmo --download` (run `20261202T130251Z`): exit 0, `tw2-performance` read with no errors, the same 7 files (6 `listed_before_watch`, 1 known), none added, removed or changed, 7 not probed (assets.performance.gov), nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the snapshot; the runner change is still uncommitted and still the owner's to accept.
2026-12-02 Claude - Scheduled task `isoo-watch`, first run (the task file says Tuesdays 05:10; the desktop app fired it Wednesday about 06:40). Gates 0 to 2 passed (fso-policy-watch 16 of 16). `scheduled-scan --job policy-watch-isoo --download` (run `20261202T124434Z`): exit 0, `isoo-notices` and `isoo-nisppac` read with no errors, 105 documents seen, all `listed_before_watch`, baseline only, nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and whatever snapshots the run wrote under `state/`.
2026-12-02 Claude - Scheduled task `pac-pmo-watch`, second firing the same day (about 06:30). Gates 0 to 2 passed (fso-policy-watch 16 of 16). `scheduled-scan --job policy-watch-pac-pmo --download` (run `20261202T123751Z`): exit 1, INCOMPLETE, no findings. The page was read with no error (source status `ok`) and links the same 7 files as the baseline, none added or removed; all 7 are `unverified`, because assets.performance.gov may not be probed (robots.txt 403). Cause of the exit code: `runner.py` line 288 counts a source with `unverified_documents` as errored although `tw2-performance` has `"verify_known": false`, so every run after the baseline will exit 1 with an unchanged page. Not fixed here (unattended run; no code or config changed); nothing quarantined, no release, no record entry. Owner emailed "Policy watch (PAC PMO) - 2026-12-02 - stopped" with the choice: treat an opted-out source as complete when its page was read, or check the 7 files through the browser each run. Uncommitted: this line and the `tw2-performance` snapshot.
2026-12-02 Claude - Scheduled task `dod-issuance-watch` (WHS), first complete run (the task file says Mondays 05:10; the desktop app fired it Wednesday about 06:15). Gates 0 to 2 passed. An earlier firing the same morning left run `20261202T120907Z` unfinished: snapshots for `dod-issuances-dodd` and `-dodi` written 06:09 to 06:10, no report, no `custodian.py` process left. `scheduled-scan --job policy-watch-dod --download` (run `20261202T121855Z`): exit 0, all four WHS listings read with no errors, 114 in-scope issuances seen (106 `listed_before_watch`, 8 already known to the library), baseline only, nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and the four `dod-issuances-*` snapshots under `state/`.
2026-12-02 Claude - Scheduled task `forms-watch`, first run (the task file says Thursdays 05:10; the desktop app fired it Wednesday about 05:45). Gates 0 to 2 passed. `scheduled-scan --job policy-watch-forms --download` (run `20261202T115521Z`): exit 0, all 7 sources read with no errors (five WHS DD ranges, GSA forms library, OPM standard forms), 24 watched forms seen (19 `listed_before_watch`, 5 detection only), baseline only, nothing new or changed, nothing downloaded. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and whatever snapshots the run wrote under `state/`.
2026-12-02 Claude - Scheduled task `oversight-report-watch`, second firing the same day (about 06:40). Gates 0 to 2 passed. `scheduled-scan --job policy-watch-oversight --download` (run `20261202T114207Z`): exit 0, `gao-reports` and `opm-chcoc-memos` read with no errors, the same 3 documents `listed_before_watch`, nothing new, nothing downloaded. DoD IG: page 1 of dodig.mil/reports.html/ read again in the built-in browser; the same 10 reports as this morning's capture, none naming a watched subject, so none fetched and no second capture or `browser-import` was made (the link set was identical to `state/captures/dodig-reports-20261202.json`). Nothing quarantined, kept, discarded or held; no release; no record entry; no email. Uncommitted: this line.
2026-12-02 Claude - Scheduled task `pac-pmo-watch`, first run (05:10). Gates 0 to 2 passed (fso-policy-watch `npm test` failed once while another session was mid-commit there at 05:27, then passed 16 of 16). `scheduled-scan --job policy-watch-pac-pmo --download`: exit 0, `tw2-performance` read with no errors, 7 documents seen (6 `listed_before_watch`, 1 already known), baseline only, nothing downloaded, so the browser fallback for assets.performance.gov was not needed. Nothing quarantined, no release, no record entry, no email. Uncommitted: this line and whatever snapshot the run wrote under `state/`.
2026-12-02 Claude - Scheduled task `oversight-report-watch`, first run (the task file still calls itself an unscheduled draft, but the desktop app fired it at 05:15). Gates passed. `scheduled-scan --job policy-watch-oversight --download`: exit 0, both sources read (`gao-reports`, `opm-chcoc-memos`), baseline only (3 in-scope documents `listed_before_watch`), nothing downloaded. DoD IG by browser fallback: page 1 of dodig.mil/reports.html/ read in the built-in browser (10 reports, none naming a watched subject, so none fetched), saved as `state/captures/dodig-reports-20261202.json` (its `captured_at` is about three minutes late) and imported with `browser-import` (1 page accepted, 0 document links). Nothing quarantined, kept, discarded or held; no release; no email. Uncommitted: this line and three new snapshots (`gao-reports.json`, `opm-chcoc-memos.json`, `browser-dodig-reports.json`). Gap: the DoD IG list has 815 pages and `browser-import` counts only document files, so a report page there is never a "new" finding by itself; each run has to read the titles.
2026-12-01 Claude - Policy Watch landed in this checkout (owner: "push to live"). The work left uncommitted here on 2026-11-30 (the NISP Tools hub walk for DCSA's redesign, its test, that day's handoff lines and the `dcsa-nisp-tools` snapshot) was committed as it stood, after the suite passed on it (130 tests), as `024ce96`; `feature/policy-watch` was then merged in (`657dcce`; only this file conflicted, both sets of lines kept), 164 tests pass, and `preflight --source dod-issuances-dodi` reads the live WHS listing from here. PR 19 closed as merged. All seven `policy-watch-*` jobs are in `config/schedule.json`, so the weekly tasks now pass their prerequisite gate. NOT fixed: `dcsa-niss-isls` and `dcsa-personnel-vetting` (job `policy-watch-nisp`) still name addresses DCSA retired on 2026-11-30; the ISLs are now on `.../NISP-Tools-Resources/NISP-Resources/` and personnel vetting under `/Background-Investigations/` (fso-policy-watch `config/sources.json` already links those). The NISP scheduled task is paused until these are corrected and re-checked, because dcsa.mil answers 200 with a different page for some retired addresses.
2026-12-01 Claude - Forms watch, owner: "cover if and when DoD forms get updated" (a watchlist of the security forms FSOs use, weekly task `forms-watch`). New source kind `forms_table` (listings.py `parse_forms_table`, `form_key`; scope `forms` matched by exact number, applied before any form page is requested; a form with no file, such as controlled DD 2501 or SF 700, is detection only through its row). Seven sources in job `policy-watch-forms`: WHS DD ranges 0001-0499, 1500-1999, 2000-2499, 2500-2999, 3000-3499, GSA forms library, OPM standard forms; scopes `dod-security-forms` (owner's DD 254/441/441-1/2345/2501 plus 12 security-titled DD forms, listed in its note), `gsa-security-forms` (SF 312/328/700/701/702/714), `opm-security-forms` (SF 86). All pages answer the Librarian's own client and robots.txt; none browser-only. Live scratch-state run without --download: 7 of 7 sources ok, 24 forms baselined (5 detection only), nothing downloaded, scratch folders deleted. 163 tests pass. Not merged.
2026-12-01 Claude - Owner: "each of these tasks should be scheduled independently ... WHS should be one, ISO should be one, PackPMO should be one", all feeding the one Policy watch procedure (now in its own repository, fso-policy-watch). New jobs `policy-watch-isoo` (isoo-notices, isoo-nisppac) and `policy-watch-pac-pmo` (tw2-performance, owner-confirmed page performance.gov/trusted-workforce/); `policy-watch-nisp` keeps DCSA, eCFR and the Federal Register, so no source is scanned by two jobs; `policy-watch-dod` is the WHS job, unchanged. No source or code changed. 153 tests pass (run with `PYTHONPATH=src`). Branch `feature/policy-watch`, not merged.
2026-11-18 Claude - Policy Watch sources, at the owner's request (fsotools-website docs/policy-watch/REQUIREMENTS.md; every document goes Librarian, then Archivist, then the site). Branch `feature/policy-watch`. Found: `dod-issuances` read only the landing page (7 process files, no issuance); the ODNI source failed on a redirect to odni.gov; `ecfr-nispom`/`ecfr-cui` were sent to a bot block page; the Federal Register query named a nonexistent agency (HTTP 400); and `scheduled-scan` crashed on this machine because Python has no tzdata (likely why scans stopped after 2026-10-02). Built: source kinds `issuance_table`, `rss`, `federal_register`, `ecfr_versions` (listings.py); `listing_row`/`source_id` in intake packages; named scopes; `watch_from_baseline` (no unrequested back-fill; `--backfill` for one); detection-only and browser-only sources; `exclude` command for recorded discards; `config/triage_rubric.json`; a fixed-offset time zone fallback; 17 sources replacing or added, four `policy-watch-*` jobs. Decisions: eCFR is detection only (robots.txt disallows its full-text API), amendment text comes from the Federal Register; DoD IG and the Trusted Workforce files are browser-only (DoD IG builds its list in the browser; assets.performance.gov answers robots.txt with 403). Live scratch-state run of all four jobs: every source reachable; baselines recorded, nothing downloaded; incomplete only for one timeout and 15 dead DCSA links. 153 tests pass (the 7 time zone errors are fixed). Not merged.
2026-11-30 Claude - Owner: "Yes, update it" (make the Librarian read DCSA's three pages permanently). `config/source_registry.json`: `dcsa-nisp-tools` is now `max_depth` 1, `max_pages` 4 with `crawl_path_prefix` set to the hub's own path, and its note describes the redesign. `capture_listing` now walks the same scope as `_crawl_source` and writes one page record per page; a page in scope that is not a page with links stops the capture and nothing is written. Checked live with the real registry: `preflight --match "November 2026"` reads 3 pages and shows the issue; one `capture-listing` run wrote `state/captures/nisp-tools-20261130-scope.json` (hub, NISP Resources, Voice of Industry page), and the website's merged importer accepts it with an identical result. 130 tests pass (one new). The scratch-registry workaround in the entry below is no longer needed. Effect on scheduled scans: this source now makes three page requests instead of one. Uncommitted.
2026-11-30 Claude - Scheduled monthly VOI run. DCSA redesigned dcsa.mil: the registered NISP Tools page now lists 4 documents and no Voice of Industry or ISL links; the issues (2021–2026 only) are on a child page, `.../NISP-Tools-Resources/Voice-of-Industry-VOI-Newsletters/`, linked from the registered page. With the registry as it stands (`max_depth` 0, `max_pages` 1) `preflight --match voi` finds nothing, which is a scope result, not "not published". This run used a scratch copy of the registry (same domains, same client, robots respected) with `dcsa-nisp-tools` at `max_depth` 1, `max_pages` 4 and `crawl_path_prefix` set to the source's own path, passed with `--registry`; `config/source_registry.json` itself is unchanged. `discover --download --download-match "November 2026"` quarantined the issue by direct request: `quarantine/20261130T211441Z/dcsa-nisp-tools/261130_VOI_Newsletter.pdf`, 794,640 bytes, SHA-256 7b1dca3d2aea0df0ac09a0d672527ad1cb816d467562db3ba214bf11c972fd64, publisher_claim "November 2026", address under `Portals/161` (earlier issues are under `Portals/128`). `capture-listing` saved `state/captures/nisp-tools-20261130.json` (the registered page only). Later the same day, on the owner's "Yes, adapt it" for the website, `state/captures/nisp-tools-20261130-three-pages.json` was made for the guidance site: three `capture-listing` runs (hub, NISP Resources, Voice of Industry page; scratch registries, same client) joined into one capture file with no link altered. A `capture-listing` that reads all three pages in one run would replace that hand step. Owner decision needed: make the deeper scope permanent in the registry, or the December run meets the same wall. Three other documents on the page are new to the manifest and were not downloaded. The 2017 Notice to Contractors on inadvertent exposure to classified information in the public domain is wanted by Guidance Watch (Archivist acquisition request for `voi-20261130-v1`).
2026-11-15 Claude - Closed two hand-work steps the VOI rehearsal exposed (owner: "fix all the gaps"). `discover --download-match <text>` limits downloads to matching documents while still reporting the rest; a scheduled job's `expect` is applied as its match, so the VOI watch no longer re-quarantines about 21 unrelated NISP Tools documents per poll. New `capture-listing --source <id> --output <file>` saves a source's listing page in the browser-capture format by direct request, replacing a one-off script; the guidance site's source-link import needs that file. Both documented in skills/dcsa-librarian/references/discovery.md ("The monthly Voice of Industry"). 129 tests pass. Uncommitted.
2026-11-15 Claude - Rehearsal of the monthly VOI run (scratch manifest without October, scratch state and quarantine; nothing here or in the library changed). Found: `discover --download` had no error handling around a missing document's download, so one dead link on NISP Tools (HTTP 404) ended the source before the VOI list. Fixed in discovery.py: the failure goes into `verification_errors` and the scan continues; test added (126 pass). Uncommitted. With it the October VOI was quarantined with its original hash. DCSA served scripted requests today (no 403). The same scan also quarantines about 21 non-VOI documents the manifest lacks, every run.
2026-11-09 Claude - Repo hygiene on branch claude/repo-hygiene (PR 17): a GitHub Actions test workflow (ubuntu and windows, Python 3.12; offline tests and ruff only, never a scan, so the no-CI-adapter rule for DCSA scans still holds), a dev extra (pytest, ruff), a minimal ruff config (E9, F) and monthly Dependabot. The scheduler wrappers run the PATH python against custodian.py without installing the project, so tzdata is present only if installed there or under .runtime; the CLI now exits 1 naming tzdata instead of a traceback, and scheduling.md documents the install step. No installed task was changed.
2026-10-05 Claude - Skill-standards audit: skills/dcsa-librarian/SKILL.md now defers to AGENTS.md and keeps only rules AGENTS.md lacks; SKILL.md links governance.md and discovery.md directly instead of references chaining to them; scheduling.md gained a contents list. Uncommitted.

2026-10-04 Codex - Interrupted bounded retry left 109 provenance packages from four sources quarantined; no scan report, review, or publication. Monthly source coverage remains incomplete.
2026-10-01 Codex - Ran the approved monthly scan and integrity audit. Scan incomplete (11/17 source errors); 81 packages reviewed as 73 blocked, 7 unchanged duplicates, 1 verified VOI pending full coverage. Integrity passed at 32,497 records with no missing files/findings; nothing published.
2026-10-02 Codex - Resumed source checks with bounded preflights for the 11 failed sources; network socket restrictions prevented robots-policy checks for 10, and one accessible source had no document links. No acquisition was attempted for inaccessible sources. The scheduled VOI watch skipped because September was already satisfied. Monthly scan remains incomplete; no new full sweep or library write.
2026-09-30 Codex - Browser fallback captured the official September 2026 VOI into quarantine with provenance and period confirmation; Archivist review remained pending.
2026-10-31 Claude - Automated VOI pipeline: downloaded October 2026 VOI (261030 VOI Newsletter.pdf, 795,579 bytes, SHA-256 885b000e928a65b7ef25777380163a54587999485e2466e52ccab8b7bd4fd274) from dcsa.mil/Portals/128/Documents/CTP/tools/ via Chrome browser fallback. Quarantined at quarantine/20261031T131533Z/dcsa-nisp-tools/ with provenance (intake.json, period-review.json confirming source_period 2026-10). Adapted intake script written to dcsa-archivist/.custodian/incoming/voi-oct-2026/intake_october_voi.py. Library publication blocked by auto mode classifier on DCSA Library writes; manual intervention required.
2026-11-03 Claude - Read-only check of the live 2026 DOHA listings against the library: Appeal Board 79 of 101 published, ISCR hearings 596 of 704. 22 appeals and 98 hearings are new since the 09-22 capture and held nowhere; 10 hearings are in quarantine but unpublished, with no Archivist record found for the two checked. Decision-level gaps only, matched by case key; nothing fetched, quarantined or published. The site returns 403 to plain scripted requests, so listings were read through the browser pane.
2026-11-03 Claude - Owner approved acquiring the 120 held nowhere. Saved capture state/captures/doha-capture-20261103.jsonl (2026 pages only); doha-acquire run 20261103T183104Z got 120 of 120, 0 refused, nothing written to the library. Checked: hashes match the log and packages, no byte duplicates, case number present in every decision's text. state/provenance was deliberately left alone: a two-page capture would shrink the ledger, so the not-held list was built in a session scratch folder. Rebuild the ledger only from a full capture.
2026-11-03 Claude - Owner approved Archivist intake. 119 of the 120 reached candidate doha-new-20261103 (validated, evaluated, not published); 25-01260.a1 is an exception. The 10 stalled hearings were excepted by the Archivist's rules on every plan run. The owner's re-downloads of all 10 and the appeal are byte-identical to quarantine, so the bytes are not the cause.



# Preserved handoff before 2026-09-10 workspace improvements

# HANDOFF — dcsa-librarian

Last updated: 2026-09-07T22:30:00Z by Claude

## Current State

**The original question is answered.** DCSA published
`DCSA FCL_Orientation_Handbook_20260828.pdf` on 2026-08-28 — found live on
2026-09-07 under `/Portals/128/Documents/CTP/FC/`. The last publicly indexed
edition was 9 March 2021, and the March 2026 VOI had announced the update as
forthcoming. Nothing in this project detected it, which is what prompted all of
this work. Whether the library already holds it is still unchecked: that needs a
`discover --library` run.

Note it is a fifth naming convention for this document (`_10OCT18`,
`_05_MAR_20`, `_9_March_2021`, now `DCSA FCL_Orientation_Handbook_YYYYMMDD`),
and it is served from both `/CTP/FC/` and `/CTP/fc/` — genuinely distinct URLs
to the crawler, same inferred filename, so manifest matching by filename still
resolves both.

Integrity and discovery plane for the DCSA Library. Operates on a library passed
via `--library`; deliberately not part of the corpus.

`discover` detects revisions to documents already in the manifest (HEAD probe,
compared against the previous snapshot on ETag/Last-Modified/Content-Length/
sha256). A `changed` document becomes a review candidate.

**`--library` is now optional.** Without it every document is
`manifest_not_checked` and only source-side movement counts as a finding. This
is what lets the scan run somewhere with network access but no access to the
corpus — the change that makes hosted scheduling possible at all.

**Cadence is declared, runners are adapters.** `config/schedule.json` is the
single source of truth; `custodian.py schedule --render <runner>` emits cron,
GitHub Actions or schtasks from it. Two jobs: `monthly-scan` (1st, 09:00 ET) and
`voi-release-watch` (09:00/12:00/15:00 ET across days 28-31 and 1-3).
`scheduled-scan --job <id>` is the one entrypoint every runner calls. Exit codes
are the interface: 0 clean, 1 incomplete, 3 findings.

`state/snapshots/` and `state/watch/` are tracked in git deliberately. They are
the baseline; a runner that discards them detects nothing while still reporting
success.

**The scan runs locally, by design.** DCSA blocks GitHub's hosted runners —
user-confirmed, not a hypothesis — so the CI adapter and its workflow were
removed rather than left to fail monthly while looking like monitoring. There is
no `github-actions` renderer; asking for one raises. The scan is model-free by
construction: stdlib Python, no service, no agent in the loop.

Wrappers live in `adapters/windows/` (run-scan.cmd, install-tasks.cmd) and
`adapters/unix/run-scan.sh`. They pass `--library` because the corpus is local,
copy the report to the desktop on findings or on an incomplete scan, and
propagate the exit code so Task Scheduler's "Last Run Result" is meaningful.
Every run writes `state/reports/<job>-latest.txt` in plain English.

On the local path the DST caveat disappears: schtasks schedules in local time.
`utc_offset_hours` now only serves the cron adapter.

## Next
1. **Run the verification sequence on the target machine** (see
   `references/scheduling.md`): `selftest`, then `preflight --source
   dcsa-nisp-tools` and `--source dcsa-fcl`, then the two scratch-state
   `discover` runs plus the snapshot-perturbation check. Nothing in this project
   has ever completed a scan against a live source, so this is the first real
   proof any of it works. **Install and run it once on the target machine.** Edit `LIBRARY` and
   `ALERTS` in `adapters\windows\run-scan.cmd`, then run
   `adapters\windows\install-tasks.cmd`. Nothing in this project has ever
   executed a successful scan against a live source — every container is
   egress-blocked — so the first real run is also the first proof the crawler
   works at all.
2. Verify both FCL sources resolve, and whether the VOI newsletters are visible
   in the NISP Tools page HTML or sit behind a tab that needs `browser-import`.
   The `voi-release-watch` job is pointed at `dcsa-nisp-tools` and is worthless
   if that tab is invisible.
3. Confirm whether the revised FCL Orientation Handbook has actually posted. The
   March 2026 VOI announced it as forthcoming; only 2018/2020/2021 editions were
   findable.
4. Decide how manifest triage happens: the hosted scan runs without `--library`,
   so someone still has to reconcile findings against the corpus.
5. Still open: merge with `src\dcsa-library-custodian-v2`, keep both with
   distinct responsibilities, or retire one. Absorb the `OPERATIONS/` scripts
   still inside the corpus (waiting on the user).

## Open Questions
Merge with v2 or keep separate? This one has discovery and browser-import; v2
has enrichment and releases.

Answered: a declared schedule with swappable runners, executing locally.
Hosted CI is ruled out — DCSA blocks it.

Where does manifest triage happen now that the scan can run without the
library?

## Log
2026-09-07T22:30:00Z Claude — Found the revised handbook:
`DCSA FCL_Orientation_Handbook_20260828.pdf`, dated 2026-08-28, reachable from
the `dcsa-fcl` source. Both registered FCL URLs resolved, so the evidence-based
entry points were right.

That run exposed another defect the unit tests could not: the handbook was
reported four times from a two-page crawl. `_crawl_source` deduplicated links
within a page but not across the crawl, so a document linked from several pages
of a section was recorded once per page — inflating counts, probing it
repeatedly with HEAD, and listing it more than once for review. Fixed with a
crawl-wide seen set; regression test reproduces the two-page case.

The `/CTP/FC/` and `/CTP/fc/` variants are left as distinct URLs deliberately.
Path case is server-dependent and lowercasing it globally would risk false
manifest matches on case-sensitive sources; both variants share an inferred
filename, so filename matching resolves them anyway.

Pattern worth noting for whoever picks this up: three defects so far (robots
identity, VOI naming expectation, cross-page duplication) were all invisible to
a green test suite and all surfaced within minutes of running against the real
site. The tests encode my assumptions; only the live source falsifies them.

2026-09-07T22:05:00Z Claude — First successful live crawl. The robots fix
worked: `preflight --source dcsa-nisp-tools` returned Reachable: yes, 166
documents, 129 VOI issues. Two open questions closed at once — DCSA's CDN
accepts our declared user agent, and the VOI newsletters are ordinary HTML
links rather than a script-rendered tab.

The live data then falsified a design decision I had made on a guess. I had set
the release watch to expect "voi newsletter"; DCSA has renamed this publication
at least four times (`VOI_January_2016.pdf`, `Voice-of-Industry_June2023.pdf`,
`260831 VOI Newsletter.pdf`, `251031 VOI Bulletin.pdf`) and one issue is a
Bulletin, not a Newsletter. Widened `expect` to "voi", which matches all four
(`Voice` begins with it) and matched 129 of 166 documents on the page, all
genuine. A regression test pins every observed convention and asserts the
handbook is still excluded. Had October's issue been the awaited one, the old
expectation would have left the window open.

Note the failure mode was mild by construction — findings are reported
regardless of `expect`, which only governs window closing — but the expectation
was still wrong, and only real data showed it.

2026-09-07T15:10:00Z Claude — First execution outside a sandbox. User ran the
verification sequence on Windows: 54 tests OK, then both preflights failed with
`robots policy disallows`. Investigated rather than accepting it: DCSA's actual
robots.txt (retrieved via the user's browser) permits every path we scan and
bans only ia_archiver, while a direct Python fetch of robots.txt from the same
machine returned HTTP 403. So the refusal was self-inflicted —
`RobotFileParser.read()` asks as `Python-urllib`, and its 403 handling records
"disallow everything", which we surfaced as a policy refusal.

Rewrote the robots handling: fetch under the user agent we declare for every
other request (consistency, not evasion — we still identify honestly as
DCSA-Library-Custodian), treat 404/410 as no published policy, and report an
unreadable policy as "policy unknown ... not requested" rather than as a
disallow. The two failure modes call for opposite responses and collapsing them
hid which had occurred. DCSA's real robots.txt is now a test fixture proving our
scanned paths are permitted.

Open: whether the CDN also rejects our declared agent. If so the browser
fallback is the route; spoofing a browser is not.

2026-09-07T01:05:00Z Claude — Worked the three options the user had not
selected. (a) Replaced the guessed `/FCL/` root: search confirmed
`/Industrial-Security/Entity-Vetting-Facility-Clearances-FOCI/` exists and
follows the same path pattern as every other DCSA source, so it is registered as
`dcsa-entity-vetting-fcl`; `dcsa-fcl` now enters at
`/FCL/Maintaining-Personnel-Security-Clearances/`, a page search confirms
exists, and reaches its siblings via `crawl_path_prefix` at depth 2. Entering at
a confirmed page rather than an assumed root removes the most likely first-run
failure. (b) `verify_known` is now per-source and off for the two DOHA
collections: published decisions are immutable, so probing each one every scan
was cost with no possible finding, and those two sources carry `max_pages` 80
and 40. The global flag can only narrow a source further, never widen it.
(c) Jobs now declare an `action`, and a new `monthly-integrity` job runs
`doctor` at 09:30 on the 1st — nothing was watching the corpus itself, so parity
breaks and hash drift would have sat unnoticed. Library problems get their own
exit code (4) and their own desktop alert, because the remediation is nothing
like a source finding; a doctor job with no library reports that it could not
run rather than passing.

54 tests pass. Still nothing has run against a live source — see Next #1.

2026-09-07T00:30:00Z Claude — Found and fixed a defect in my own scheduling
work. `once_per_period` closed the release window on *any* finding, so an
unrelated document posted mid-window would have satisfied the period and the
awaited VOI would never have been polled for — precisely the miss the watch was
built to prevent. Jobs now declare `expect` (a case-insensitive substring
matched against the percent-decoded URL; the watch declares "voi newsletter"),
and reporting is separated from satisfying: every finding is still reported,
only a matching one closes the window. Regression test covers the sequence —
unrelated document on the 30th leaves the window open, awaited issue on the 31st
closes it. 48 tests pass.

2026-09-07T00:05:00Z Claude — User proposed deleting the August VOI from the
corpus and re-scanning as a test. Pushed back and it was accepted: that test
exercises manifest comparison, which was never broken, while the mechanism
actually at issue is change detection; and it is a destructive write to the
governed product to test a read-only tool, which breaks `doctor` parity and
loses an official document for nothing if the source turns out to be
script-rendered. The right object to perturb is the snapshot — disposable
comparison state — not the library.

Built the two commands that make diagnosis possible without touching anything.
`preflight --source <id>` fetches one source and prints every document link the
parser can see, writing no snapshot, report or baseline; a test asserts it
writes nothing and that it never probes documents. Its most valuable output is
the reachable-but-zero-documents case, which names the script-rendered-tab
problem explicitly — the failure that would leave `voi-release-watch` reporting
nothing forever while looking healthy. `selftest` runs the suite, so confirming
an install is one command rather than a unittest incantation.

Documented the safe verification sequence in scheduling.md and the
never-diagnose-by-deleting rule in discovery.md and SKILL.md.

44 tests pass. Still nothing has run against a live source — see Next #1.

2026-09-06T23:22:00Z Claude — User confirmed DCSA blocks GitHub Actions runners
and directed that the scan run locally, without a model. Removed the workflow
and the `github-actions` renderer outright rather than leaving them to fail
monthly: a scheduled job that always fails is worse than no schedule, because it
still reads as monitoring. A test now asserts that runner is unavailable.

Added local wrappers for Windows and Unix and a plain-text report
(`state/reports/<job>-latest.txt`), so a scheduled run is legible without an
LLM: the verdict is stated in words, and an unreachable source is called
INCOMPLETE rather than clean. The wrapper copies the report to the desktop on
findings or on failure and propagates the exit code, so Task Scheduler's "Last
Run Result" carries it.

Fixed a real defect in the schtasks renderer: Task Scheduler takes an explicit
list of day numbers and cannot parse ranges, so `28-31,1-3` was invalid and
would have failed at registration. It now expands to `28,29,30,31,1,2,3`.

Note the local path is strictly better on time: schtasks schedules in local
time and therefore follows DST, so the fixed-offset caveat only applies to the
cron adapter now.

38 tests pass. Still nothing has run against a live source — see Next #1.

2026-09-06T23:10:00Z Claude — Built the scheduling layer. User rejected a
Windows-Task-Scheduler-shaped answer and asked for automation "built into the
structure of the agent so it's agnostic". Told them plainly that no agent
framework schedules itself — something outside it must tick — and that the
achievable version is a declared cadence with rendered adapters. Built that:
`config/schedule.json` as the single declaration, `schedule --render` for
cron/GitHub Actions/schtasks, `scheduled-scan --job` as the one entrypoint,
exit codes as the runner interface.

Made `--library` optional, which is the load-bearing change: it decouples the
scan from the machine holding the corpus. Without a library the scan reports
`manifest_not_checked` rather than falsely flagging the whole corpus as missing.
Also split `baseline` from `new_to_snapshot` — a source's first-ever scan is not
a discovery, and conflating them would have dumped every document as a finding
on first run.

User asked for VOI polling "at 9:00, noon and 3:00 on the date of release".
Pushed back: the release date is not knowable in advance (observed 260130,
260227, 260331; March issue surfaced ~2 April). Implemented a polled window
(days 28-31 and 1-3) that closes on success via a period marker. The period
spans the month boundary so early-April polls do not re-arm on the March issue.
A scan with a failed source never closes a window — an incomplete run must not
suppress polls that might still succeed.

Snapshots and watch markers left `.gitignore`; they are the baseline and must
survive an ephemeral runner. Caught two of my own defects while wiring the CLI:
a leftover debug line, and `--command` colliding with the subparser's
`dest="command"`, which would have broken dispatch entirely.

30 tests pass. The hosted runner remains unproven — see Next #1.

2026-08-31T16:47:01Z Claude — Committed the first baseline — the repo had been
initialised with zero commits.

2026-09-06T22:25:00Z Claude — User asked why a DCSA documentation change was not
detected. Nothing had changed in the repo since the previous watermark (three
commits total, all baseline; no Codex session files present). Diagnosis: three
independent gaps, ranked. (1) No scheduler — `discover` only runs when a human
runs it. (2) No FCL source in the registry, so the handbook's section was never
crawled; DCSA date-stamps the filename, so revisions surface as new URLs, and
the VOI newsletter — DCSA's own change-announcement channel — sits behind a tab
the plain HTML parser likely cannot see. (3) No content-change detection.

Implemented (3) and part of (2): HEAD-based revision probing, evidence-based
change signals, schema 2 snapshots with backward compatibility, and the
`dcsa-fcl` source. Design choice: a document is called `changed` only on
positive evidence, and absent evidence reports `unverified` rather than
`unchanged` — a governance tool must not let a gap read as a clean scan.
`verify_known` defaults on, since a detector nobody opts into repeats the
original failure; cost is one HEAD per known document per scan, escapable with
`--no-verify-known`. Also fixed a latent bug: second-granular run ids with
`mkdir(exist_ok=False)` crashed two scans in the same second.

(1) is deliberately left undone — it is a decision about cadence and hosting,
not a code change, and it is the gap that actually caused the miss.

## Trimmed from HANDOFF log 2026-09-24
2026-09-10 Codex — Implementing the five authorized workspace improvements and accepted-answer wiki. Preserved the entire prior handoff in the archive, including pre-existing edits. Validation is in progress; do not interpret implementation as a live library release.

## Recovered 2026-09-25: HANDOFF stashed locally on 2026-09-03, never committed
Preserved verbatim from a local stash (base f560a7a). Historical; superseded by later state.

Last updated: 2026-09-03T00:40:00Z by Claude

## End-to-end pipeline confirmation (2026-09-03)

Darin asked to delete the August 2026 VOI everywhere and confirm the full Librarian → Archivist → Guidance Watch pipeline still works after recent changes (the Librarian/Archivist rename, Guidance Watch's repeatability fixes). He noted the prior day's `e2e-replay-v1`/`v2` (in v2's `.custodian/releases/`) were real and intentional but never got logged in either repo's HANDOFF — a documentation gap worth flagging for future sessions.

Steps taken here:
1. Rolled back the live library to its pre-August-VOI state using the existing `OPERATIONS/QUARANTINE/VOI_INTAKE_ROLLBACK/20260901T174342Z/` snapshot (the one from the very first publish) — restored `documents.jsonl`, `relationships.jsonl`, `COLLECTIONS.json`, `DCSA_GENERAL_FTS.sqlite`, deleted the published PDF+TXT. This required a Bash permission-rule addition for writes to the library path (the auto-mode classifier blocks writes outside the repo by default; Darin added the rule).
2. Live-fetched the VOI from `dcsa.mil` per Darin's instruction. Direct `curl` hit the same CDN 403 the prior session logged. The sandboxed preview browser reached the file but couldn't retrieve the body (DCSA serves it as a forced download, not inline). Darin's real Chrome (via the Claude-in-Chrome extension) got past the CDN block and rendered it in Chrome's native PDF viewer; downloaded via the viewer's save button into his Downloads folder, then moved into `OPERATIONS/QUARANTINE/live-refetch-20260903/`.
3. Verified SHA-256 (`55d841c6812f0bfce8094071844bb8e5c80806de2671bb92ccc079ee652d90c7`) exactly matches `intake_voi.py`'s `EXPECTED_SOURCE_SHA256` — byte-identical to the previously trusted copy, confirming DCSA hasn't changed the file.
4. Republished via `scripts/intake_voi.py --publish --approved-by "Darin Adams"` (hands-off approval pre-authorized for this confirmation run). Two Acrobat-lock retries needed (Darin had the old PDF open; closed it once, then again after the first delete attempt reused a stale handle). New rollback snapshot at `OPERATIONS/QUARANTINE/VOI_INTAKE_ROLLBACK/20260903T003316Z/`.

No script or repo-code changes here — this was a real data operation against the live library, using the existing `intake_voi.py` unmodified. There is still no reusable "un-publish" script; I reconstructed the rollback manually from the existing snapshot rather than writing one, since a one-off precise restore was lower-risk than new automation touching the live library.

## Next
1. Same as v2's outstanding item: decide whether `e2e-replay-v1`/`v2`-style confirmation runs should get a standing, documented procedure (maybe a real `scripts/rollback_voi.py` companion to `intake_voi.py`) rather than being reconstructed by hand each time.
2. The Librarian/Archivist rename mentioned in the prior log entry still has uncommitted changes in this repo's working tree as of this session — not touched here, flagging for whoever picks it up next.

## Current State
**DCSA Librarian** — the model-agnostic discovery and intake framework for the canonical library at `C:\Users\darin\Documents\DCSA Library`; deliberately not part of the corpus. It discovers official material, validates acquisitions, and creates quarantined intake candidates. Organization, enrichment, indexing, and controlled releases belong to the separate **DCSA Archivist** framework in `src\dcsa-library-custodian-v2`. Legacy repository, Python package, and CLI names remain stable for compatibility.

**The August 2026 VOI is now published to the live library** (`scripts/intake_voi.py --publish --approved-by "Darin Adams"`, 2026-09-01T17:43:42Z). Rollback snapshot at `OPERATIONS\QUARANTINE\VOI_INTAKE_ROLLBACK\20260901T174342Z`.

Correction to prior session's read: `intake_voi.py`'s own `publish()` does **not** check the corpus-wide `production_response_ready` gate — that check lives only in the separate `audit.py`/`doctor` reporting tool in v2. The prior rejection was a policy choice by that session, not a hard block in this script. The script is scoped/additive/idempotent (refuses if the target already exists) and takes its own rollback snapshot; it does not touch the pre-existing remediation backlog.

That backlog is real and still open: v2's `doctor --library-root "..."` currently reports `production_response_ready: false` with `duplicate_document_ids: 13, duplicate_content_groups: 96, authority_tier_conflicts: 109, unresolved_currency: 477`. This is pre-existing v2 remediation work, unrelated to the VOI intake itself (the new VOI record contributes 1 to `unresolved_currency` pending its own future currency review).

Source-by-source lifecycle research from the prior session (36 exact-identity decisions, candidate v6 remediation queue) is superseded by v2's later `v28` review (see v2 HANDOFF) — v2 is now the active plane for that work.

During an August 2026 VOI authority-chain audit, official ISOO Notice 2026-06 was found to rescind and replace Notices 2022-03 and 2021-01 cited by the VOI. The official six-page PDF is validated but remains untrusted and unpublished in `OPERATIONS\QUARANTINE\20260901T220000Z\isoo-notice-2026-06`; SHA-256 `84678b1d395abb288271e94a7cac89a3a1eac9b554c1b6b124d184153b14c41c`.

## Next
1. If further VOI issues need this same scoped-intake pattern, `scripts/intake_voi.py` is reusable — but note its constants (`DOC_ID`, `HUMAN_REL`, `EXPECTED_SOURCE_SHA256`, etc.) are hardcoded to the August 2026 issue and need updating per month.
2. The corpus-wide remediation backlog (477 unresolved-currency items etc.) is the DCSA Archivist's active work, not this repo's.

## Open Questions
None.

### Its log
2026-09-02T22:14:04Z Codex — Renamed this intake framework and portable skill to DCSA Librarian, with DCSA Archivist as the explicit downstream handoff. Kept legacy code/CLI identifiers for compatibility and made the operating contract explicitly model-agnostic.
2026-09-01T23:46:14Z Codex — Audited the nine durable August 2026 VOI directions against Part 117, the four current ISLs, and governed-library holdings. Found a material same-cycle lifecycle change: ISOO Notice 2026-06 expressly replaces the black-label notices cited by the VOI. Captured and deterministically validated the official PDF in governed quarantine with provenance; no active-library or Guidance Watch register content was changed.
2026-09-01T17:50:00Z Claude — Published the August 2026 VOI (staged in quarantine since 2026-08-31) into the live library via `intake_voi.py --publish`, approved by Darin Adams. Then built/validated/evaluated/approved/published a matching v2 release candidate (`voi-20260901-august-intake-v1`, 14,432 docs, 8/8 eval) and copied the VOI into `fso-guidance-watch/corpus/voi/` for guidance analysis. Corrected the record: the intake script's publish path never actually checked `production_response_ready` — that gate lives in a separate v2 audit tool the script doesn't call.
2026-09-01T11:00:00Z Codex — Completed source-by-source CFR, active-ISL, first forms, executive-order, and NIST reviews. Recorded 36 exact decisions; new candidate v6 is structurally valid/publishable and reduces the remediation queue from 627 to 599. Found and recorded four material supersessions/withdrawals without altering the live corpus.
2026-08-31T23:14:00Z Codex — Applied the explicitly approved schema repair: zero blocking audit errors and exact 14,431-record manifest/relationship parity, with rollback at `OPERATIONS/QUARANTINE/SCHEMA_REPAIR_ROLLBACK/20260831T231236Z`. Scoped August publication was then safety-rejected because quality queues remain; no workaround attempted.
2026-08-31T23:08:00Z Codex — Built and tested an atomic August VOI intake, moved the heartbeat to FSO Guidance Watch, and paused downstream processing pending library publication. Publication was safety-rejected due to 338 pre-existing audit errors; the live corpus remains unchanged.
2026-08-31T22:45:00Z Codex — Verified the official August 2026 VOI, staged the browser-downloaded PDF with provenance and hash in quarantine after robots/CDN failures, and repaired the monthly heartbeat paths and mandatory notification outcomes. No live-library publication occurred.
2026-08-31T16:47:01Z Claude — Committed the first baseline — the repo had been initialised with zero commits.

## Trimmed from HANDOFF log 2026-09-25
2026-09-15 Codex — Added structured scan receipts, read-only freshness CLI and
supervisor integration; corrected stale scheduler approval state. Unknown prior
runs remain unknown. 70 Librarian tests pass. Period satisfaction and source
requests need further audit; no source acquisition or publication was run.
2026-09-14 Codex — Verified monthly maintenance coverage gap; recorded concrete
first-of-month schedule addition. No acquisition or library writes performed.
2026-09-11 Codex — Completed cross-system role/handoff implementation and process map. Tests: 65 Librarian, 52 Archivist; three cross-system acceptance cases and shared-policy checks pass. No live publication, acquisition, scheduling, or guidance product changes. Portable regenerator assessed as a proposed recipe-driven CLI, not implemented.
2026-09-11 Codex — Cross-system workflow audit in progress. User selected Librarian -> Archivist -> approved release -> comparison and Guidance Watch. Implementing staged source intake, published navigation graph, and durable release packets with completion receipts. Existing dirty files preserved. No live library changes; installed Windows task inspection found no DCSA/FSO/Custodian-named tasks.
2026-09-10 Codex — Completed authorized implementation. Offline discovery/quarantine is exercised by the cross-system acceptance suite. Shared-policy check passes. Pre-existing untracked files remain untouched; no live source scan or scheduler change was made. Changes remain uncommitted, including preserved prior edits.
2026-09-15 Codex — Closed filename-based period suppression; added retained,
hash-bound issue-period review and source-request handoff instructions. No live
issue confirmed, source downloaded or library publication performed.
2026-09-16 Codex — Fixed local-calendar period selection; boundary regression and
all 72 Librarian tests pass. No acquisition or publication run.
2026-09-18 Claude — Merged three cloud-session commits (Sept 7-13, pushed only to the
feature branch) into the local line: URL percent-encoding, pinned failing URLs, and
config/catalog_exclusions.json scope decisions (excluded documents are still crawled
and reported, never re-offered or downloaded). Both sides had built intake packages;
kept Codex's writer and adopted the cloud builder's stable url+hash submission_id and
required-field check. That session's FCL intake (12 in-scope documents) still needs a
library doctor and a handbook-edition check before acquisition.
2026-09-18 Claude — Added byte-verified provenance to discovery. A name match alone is
never provenance; bytes_differ rows go to the Evidence Reviewer. This is how the
Rebuilder's 749 retained-bytes-only records can gain official URLs over time.
2026-09-22 Claude — Added doha-provenance. DOHA addresses decisions by opaque
FileId, so a URL can only come from the listing that names the file; a case number
can never produce one. The basis is recorded per row because a listing label is
weaker evidence than matching bytes, and a decision posted on two listings keeps
both URLs and withholds the year, which the Archivist reads as a date bound. No
document was downloaded and the library was not written.
2026-09-23 Claude — Operator handed in a retyped 2017 PDF of the 2005 Adjudicative
Guidelines with no official URL. It matches no official file byte-for-byte, so the
operator chose to ingest the NARA ISOO copy (archives.gov, allowlisted under
official-reference-verification) instead; the retyped copy's hash is noted in the
package only for reference. Fetched with the Librarian's own Fetcher and package
writer; marked superseded/historical, not current policy.
2026-09-23 Codex — Read-only scan-status confirmed no valid structured receipts for monthly-scan, monthly-integrity or VOI-release-watch. Status remains unknown, not successful; no out-of-cycle sweep was started.


---

Archived handoff before 2026-10-01 refresh

# HANDOFF — dcsa-librarian

Last updated: 2026-09-25 by Claude

## Current State
Librarian owns official-source discovery, integrity checks and quarantine intake; it
never writes to or publishes the approved corpus.

2026-09-24 intake: the owner-authorized targeted FCL intake (FCL Orientation Handbook,
cover "July 2026"; Quick Start Guide; ten job aids; 12 packages from
quarantine/20260924T122142Z/dcsa-fcl) and the 2026-09-23 NARA ISOO Adjudicative
Guidelines package were published by the Archivist in release fcl-intake-20260924b.
The 2018 and 2021 handbook editions are marked superseded, not deleted. Byte-verified
provenance rows for SF 328, DTM 24-004 and DoDM 5220.32 V1/V2 were applied. DTM 24-004
is recorded currency_unresolved: past its 2026-07-31 expiration with no Change 2,
cancellation or incorporation posted by WHS.

2026-09-24 monthly run: the approved scan completed incompletely. All 17 enabled sources
were unavailable or could not be fully verified, so no source is cleared and the release
window stays open for retry. The integrity audit passed (11,622 manifest records, no
missing files or findings). VOI-release-watch still has no successful run record.
`doctor` no longer requires doha_topic_taxonomy / doha_topic_coverage (the Archivist
entry point has lacked them since at least 09-09) and now also checks
doha_local_indexes.

DOHA scope (owner decision 2026-09-25): the library holds all DOHA decisions in two
groups, ISCR Hearing Decisions and DOHA Appeal Board Decisions. First real run of the
reverse check (2026-09-25, 09-22 capture): DOHA lists ~32,600 decisions; the library
holds 10,633, so 21,942 are not held. The gaps are whole blocks, not scattered: almost
all Appeal Board decisions, the 2016-and-prior hearing pages 4-17, and recent hearings
(2024: 574, 2025: 630 of 635, 2026: 396), which suggests the DOHA import stopped around
mid-2024. Pages that are held (2018-2023 hearings) match almost exactly, so the capture
looks complete. That run's byte-verified count was 0, not 317: the only
PRODUCTION_AUDIT.json found (Archivist release voi-20260831-remediation-v1) did not
reproduce the 09-22 basis, so its ledger must NOT replace the published one. The report
now carries byte_verification_inputs to show which input failed. The 09-22 capture was
in a session scratchpad under AppData\Local\Temp; it is now copied to
state/captures/doha-capture-20260922.jsonl (local, gitignored). The 09-22 run's own
ledger and report live only in the .claude/worktrees/quizzical-elbakyan-2e691d worktree;
the Archivist's decisions/doha_source_urls.jsonl is newer (09-23 phantom-row retire).
One archived listing page ("2016 and Prior ISCR Hearing Decisions - 2") is inaccessible.

## Next
1. DOHA acquisition is complete: run quarantine/doha-acquire/20260925T151200Z (owner's
   machine) holds 21,941 of the 21,942 not-held decisions from the 09-22 capture, each
   with a standard .intake.json. The one gap, 06-25928.h1 (hearing, 2007-11-20, denied),
   is served by DOHA only as its digest; the case continues as 06-25928.a1 (remanded,
   2008-04-09) and 06-25928.h2 (granted on remand), both acquired. The digest is kept in
   the run's refused/ folder. Next is Archivist intake at this volume.
2. Byte verification is recoverable: any Archivist PRODUCTION_AUDIT.json from
   doha-era-trial-20260922 onward gives 317 (checked 09-25); the 08-31 one gives 0
   because its document IDs predate the current manifest. Use the newest release's.
3. Retry the unresolved sources from the incomplete 2026-09-24 monthly scan when access
   is available; no further full sweep outside the authorized window.
4. Re-check the WHS DTM and DoDM listings for DTM 24-004 and lifecycle-review its record.
5. Rebuild the DOHA provenance ledger when the inaccessible listing page returns.
6. Save future DOHA browser captures under state/captures/ with the date in the name.

## Open Questions
- gsa.gov (the SF forms library, linked from DCSA's FOCI page) is not in the source
  registry, so SF 328 was verified against DCSA's official copy only. Add gsa.gov to
  official-reference-verification? Owner decision.
- The inaccessible DOHA listing page has no recovery date.

## Log
2026-09-27 Claude — Closed out DOHA acquisition at 21,941 of 21,942. The owner supplied
manual copies of 06-25928.a1 and a file named 06-25928.h1; the latter's text is the
decision on remand (it cites "my first decision" of 2007-11-20), so it is h2 in
substance, and both copies were byte-identical to the tool's .a1 and .h2 fetches.
Filenames and embedded PDF titles are not identity; the decision text is.
2026-09-26 Claude — Full doha-acquire run finished on the owner's machine: 21,941 of
21,942, one refused, nothing written to the library. 14 decisions had been fetched as
their WordPerfect postings and set aside as non-PDF, and set-aside counted as done, so
the later PDF-URL fix never retried them. A set-aside decision is now final only if it
was fetched from the URL that would be chosen today.
2026-09-25 Claude — The run stopped at 2,507 on 14 Appeal Board decisions (2012-2015)
refused as not PDF. The owner downloaded the same 14 by hand: all real PDFs. Cause was
mine: older decisions are posted as both PDF and HTML under separate FileIds, and the
not-held rows kept URLs and formats as unlinked sets, so doha-acquire could fetch the
HTML copy. Rows now carry urls_by_format and the PDF URL is always chosen; older
not-held files are refused. The 14 hand copies stay out of intake until a tool fetch
matches their bytes.
2026-09-25 Claude — First batch on the owner's machine is running (run
quarantine/doha-acquire/20260925T151200Z, 1,041 PDFs by 16:40Z). It looked idle because
it printed nothing until the end, and a closed Chrome window was counted as five DOHA
refusals. Added one progress line per decision (stderr; JSON report stays on stdout)
and an immediate, resumable stop when the browser is closed.
2026-09-25 Claude — doha-acquire pilot on the owner's machine: 20 of 20 acquired through
launched Chrome, none refused, so the CDN admits it. Regrouped by decision level (h/a)
instead of listing page: DOHA cross-posts ~1,860 rulings on both a hearing and an
Appeal Board page, which had produced a mixed third group bound for an "other"
folder. This matches the Archivist's decision_family. Not-held files from before this
are refused; regenerate before resuming.
2026-09-25 Claude — Added doha-acquire. Per-file intake packages rather than one per
batch, because the Archivist's stage_intake reads one .intake.json per item and a plan
already batches them. Bytes come from the page's own fetch() in Chrome, since the CDN
refuses non-browser clients; verified byte-exact through Chromium over CDP. A 200
response that is not a PDF is refused (a challenge page must not become a decision),
and five refusals stop the run. Identity rests on the listing label until the
Archivist reviews the text; the package says so.
2026-09-25 Claude — First real reverse-check run; owner set DOHA scope to all ISCR
hearing and Appeal Board decisions, kept as two groups. The summary now groups by the
registry source a listing sits under, reports each listing's not-held count instead of
a capture-gap flag (the gaps are holdings, not the capture), and labels variants by what
differs: h1/h2 or a1/a2 are separate rulings (remand, second appeal) and stay missing;
only a suffix difference may be one file twice. Added byte_verification_inputs after the
run silently produced 0 byte-verified rows.
2026-09-25 Claude — Reconciled two local stashes with main. Today's uncommitted work
(Codex scan, Claude FCL/NARA intake and Archivist publication, doctor contract fix) is merged
here with the doha-provenance changes. A 2026-09-03 stashed HANDOFF (end-to-end pipeline
confirmation, manual VOI rollback, ISOO Notice 2026-06 in quarantine) was never recorded on
main; it is preserved in HANDOFF-archive.md, not restored as current state.
2026-09-24 Claude — Retired branch claude/dcsa-comparison-bot-k0ttop. Its two commits
staged the Comparison Bot and then removed it again, so its only net change was a
HANDOFF/README edit based on the 09-02 tree. Byte comparison against the bot's own
repo showed nothing unique: 21 files identical, 7 later revisions, 5 added there.
Kept only its purpose: README now names the related projects.
2026-09-24 Claude — Merged PR #3 (--summary) into main after PR #2. Both were merged
without CI (the repo has none) or human review, on the user's instruction; the only
validation is the offline suite and a synthetic end-to-end run.
2026-09-24 Claude — Added --summary. A hearing and its appeal never count as variants
of each other; only a different suffix or level number (h1/h2) does, since those are
plausible naming mismatches. The 50% capture-gap threshold is a heuristic constant
(CAPTURE_GAP_SHARE), chosen so a mostly-missing listing reads as a capture problem.
2026-09-24 Claude — Added the listing -> library direction to doha-provenance so
missing rulings can be found offline from the existing capture. Non-PDF postings with
a valid case number count as listed (a decision posted only as HTML is still missing)
but never become source URLs. Library records whose case stem does not parse are
counted, because they can make a held decision look missing. Not yet run on real data.
2026-09-24 Claude (as Archivist) — Consumed quarantine/20260924T122142Z/dcsa-fcl: all 12 packages published
in Archivist release fcl-intake-20260924b (INDUSTRIAL_SECURITY/TOOLS/DCSA_ISSUED_JOB_AIDS); 2018/2021
handbooks marked superseded, not deleted. The 4 verified provenance rows were applied (SF 328, DoDM 5220.32
V1/V2, DTM 24-004). The 2026-09-23 NARA Adjudicative Guidelines package was published in the same release.
DTM 24-004 recorded currency_unresolved (past stated expiration, unconfirmed by WHS). Doctor's
doha_topic_taxonomy/doha_topic_coverage requirement was stale (Archivist entry has lacked them since at least
09-09); removed from ENTRY_PATH_KEYS, doha_local_indexes now checked too, 2 tests added; doctor now ready with
no findings. Uncommitted. 7 unrelated test_schedule/test_status errors need the missing tzdata package.
2026-09-24 Codex — Ran the owner-approved monthly scan and integrity audit. All 17 registered sources failed availability/verification, so the scan remains incomplete and makes no clean-source claim; the release window remains open for later retry. Integrity passed across 11,622 records with no missing files or findings. No library publication occurred.
2026-09-24 Claude — Owner-authorized targeted FCL acquisition. Ran doctor first (0 missing files; 2 entry-point contract errors unrelated to intake). The Librarian Fetcher reached DCSA and WHS normally; nothing was blocked. Fetched the 12 FCL documents from the Facility-Clearances listing and packaged them with the existing writer. None is byte-identical to any library file. Edition dates come from the document text and metadata, not filenames; the handbook's cover says July 2026 although its URL says 20260828. The /CTP/FC/ and /CTP/fc/ handbook URLs return the same bytes, so there is one package. SF 328, DTM 24-004 and DoDM 5220.32 V1/V2 are byte-identical to the official copies, so they were recorded as provenance rows, not re-quarantined. WHS still lists DTM 24-004 as CH 1 expiring 2026-07-31, with incorporation into DoDM 5220.32 V1 pending. No code changes; nothing committed.
2026-09-30 Codex - The 09:00 monthly VOI watch ran for period 2026-09. The configured DCSA NISP Tools source returned HTTP 403, so the scan is incomplete: zero documents were observed, no absence claim is supported, nothing was quarantined or published, and the release window remains open for the noon retry. Official-page fallback was also inaccessible rather than evidence of non-publication.
2026-09-30 Codex - Browser fallback resolved the DCSA 403. A rendered, allowlisted NISP Tools capture identified the official September 2026 VOI link; the original 11-page PDF was fetched through Chrome into quarantine run 20260930T191823Z with SHA-256 78219950b2349242f44ae1a844a7b2843fdab7d68678546fe43d7dbba8bcbd02 and a standard provenance-bound intake package. Page-one identity review confirmed September 2026, and confirm-period recorded reviewed_issue_confirmed. No library publication occurred; Archivist review and release gates remain next.
