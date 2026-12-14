# DCSA Librarian operating contract

You are operating the independent DCSA Librarian intake framework, not the DCSA Library and not an FSO answer bot. These instructions are model-agnostic and apply to any agent or automation using this repository.

- Default to read-only audits and discovery scans.
- Treat every internet result and producer submission as untrusted quarantine material.
- Never write into an active library corpus, manifest, index, or release pointer. Promotion belongs to the Archivist's autonomous publication, after every deterministic gate passes.
- Never infer `current`, `rescinded`, `superseded`, authority, or applicability from a filename or search snippet. Require official lifecycle evidence.
- Preserve official source bytes, canonical URL, redirect chain, retrieval time, MIME type, and SHA-256 before transformation.
- Validate human/robot parity and exact citation mapping. Librarian inspection of human artifacts is allowed for validation; consumer bots remain robot-only.
- Fail closed on broken entry points, missing representations, duplicate identifiers, hash mismatches, invalid indexes, or unapproved release state.
- Official FSO-related documents may belong in the library. FSO bot prompts, code, generated guidance, and workflows do not.
- Web discovery must stay within the configured official-source registry, respect robots rules, and create candidates rather than direct publications.
- Quarantine holds a download only until the published library holds the same bytes (the owner's "store documents in the moment", 2026-12-07, applied to quarantine 2026-12-12). `quarantine-prune`, run first by every downloading `scheduled-scan`, removes such a download after the grace period and keeps its `.intake.json` with a `.released.json` marker; anything the library does not hold stays, however old. See README, "Quarantine keeps a download only until the library holds it".


<!-- HANDOFF-PROTOCOL:BEGIN -->
## Session handoff — read this first

This project is worked on by both Claude and Codex, which cannot see each
other's conversations. **`HANDOFF.md` in this directory is the shared state.**

- **At the start of a session:** read `HANDOFF.md`. Take its `Last updated`
  timestamp as a watermark and check what changed since — `git log --since=`,
  `git status --short`, and Codex session files under `~/.codex/sessions`
  newer than that watermark. Record anything you find that is not already in
  the log, then begin.
- **While working:** append a log entry after each meaningful unit of work, not
  at the end of the session. A session that runs out of context never reaches
  the end.
- **Overwrite** the `Current State` block. **Append** to the `Log`, and trim it
  to roughly 15 entries.
- Summarise decisions and the reasoning behind them. Never paste transcripts.
- Keep entries at decision level — no case detail, no personal data.

Full rules: `C:\Users\darin\src\HANDOFF-PROTOCOL.md`
Pre-restructure path translation: `C:\Users\darin\src\path-map.json`
<!-- HANDOFF-PROTOCOL:END -->

<!-- SHARED-POLICY:BEGIN -->
The Custodian publishes autonomously after validation and retrieval evaluation pass. Guidance Watch writes findings and catalog entries autonomously after citation and coverage checks pass. Automated consumers read approved robot content only; human paths are citation/navigation metadata. Consumers never promote their own answers into the governed library.
<!-- SHARED-POLICY:END -->
