# Phases

Team: Sagar (code), Shreya (data, cases, rules, eval script, README research).
Dates: Day 1 = 30 Nov. Deadline = 7 Dec.
Current phase: PHASE 8

Rule: do not start a phase until the previous phase's exit criteria are ticked.

## PHASE 0: Setup and contract (30 Nov)
Owner: both
- [x] Repo skeleton created (this setup)
- [ ] docs/CONTRACT.md reviewed by both and agreed
- [ ] Shreya has received the project PDF and her first 3 tasks
- [ ] SIE account created, API key stored in .env (never committed)
Exit: both agree on CONTRACT.md; API key works.

## PHASE 1: SIE smoke tests (30 Nov - 1 Dec)
Owner: Sagar
- [x] Hindi voice note transcribed. Record quality in docs/SIE_NOTES.md
- [x] Handwritten chit photo read (OCR or image understanding)
- [x] PDF converted to text
- [x] Structured extraction works on a sample order
- [x] Embeddings + reranking work on a sample catalogue
- [x] Guard model works on a sample message
Exit: every item above has a result and exact model names/request format in SIE_NOTES.md. If Hindi voice is poor, decide the fallback (Hinglish text + English voice) and write the decision in WORKLOG.

## PHASE 2: Ingest + extract (1 - 2 Dec)
Owner: Sagar (data from Shreya in parallel)
- [x] ingest.py: voice, photo, PDF, text all become plain text
- [ ] extract.py: plain text becomes typed order fields (items, qty, date, amount)
- [x] Tests on at least 4 sample inputs
Exit: all four input formats produce a valid extraction object.

## PHASE 3: Match (2 - 3 Dec)
Owner: Sagar
- [x] match.py: raw item text to catalogue item_code with confidence
- [x] Three outcomes work: matched, ambiguous (ask), not_found (say so)
- [x] Messy case "Maggi 12 wala box" matches correctly
Exit: matching tests pass on Shreya's catalogue; thresholds recorded in DESIGN.md.

## PHASE 4: Decide (3 Dec)
Owner: Sagar (rules from Shreya's data/rules.md)
- [x] decide.py implements rules: stock, credit limit, pending invoices
- [x] Outputs accept / partial / hold / out_of_stock with a plain-language reason
Exit: decide tests pass for accept, partial, hold.

## PHASE 5: Reply, guard, approval (3 - 4 Dec)
Owner: Sagar
- [x] reply.py writes message in buyer's language
- [x] Guard check runs on every message before sending
- [x] needs_approval is set whenever money is committed; approval step exists
Exit: a held order never sends a commitment message; a guarded message is blocked in a test.

## PHASE 6: Integration + eval (4 - 5 Dec)
Owner: both
- [ ] Pipeline runs end to end on all 5 demo cases
- [x] Shreya's eval script compares output JSON to expected JSON and prints a score
- [x] Failures fixed or documented honestly
Exit: eval score recorded in WORKLOG.

## PHASE 7: UI + demo (5 - 6 Dec)
Owner: Sagar
UI lives in web/ (Next.js), backend in api/ (FastAPI). UI work starts only after Phase 6.
- [ ] Simple UI: upload input, show decision, JSON, message, Approve button
- [ ] Demo script written (Shreya)
Exit: full demo can be run from scratch in under 5 minutes.

## PHASE 8: Buffer and submit (6 - 7 Dec)
Owner: both
- [ ] No new features. Bug fixes only.
- [ ] README complete (closest existing product, run instructions)
- [ ] Submitted before the deadline

## Open boxes (checked 2026-12-06 by Claude)
- PHASE 0 contract agreed / Shreya tasks / key in .env: not verifiable from the repo; Sagar and Shreya tick.
- PHASE 2 extract.py: the box names date and amount; neither is extracted (scope decision pending).
- PHASE 6 end to end on all 5 cases: all 5 run (2026-12-07), but c02 (Whisper misheard) and c03 (OCR unreadable) fail; eval 3/5.
- PHASE 7 Simple UI: built and compiled, not yet clicked through in a browser.
- PHASE 7 Demo script: docs/DEMO_SCRIPT.md drafted by Claude; c02 and c03 parts not yet run; Shreya reviews.
- PHASE 8 README complete: closest existing product section filled in 2026-12-07 (Bizom; Shreya to review). Results updated 2026-12-07 with the live run (eval 3/5; c02/c03 fail on speech/OCR reading) and the holdout (12/15). Sagar/Shreya review and tick.
- PHASE 8 No new features / Submitted: in progress.
