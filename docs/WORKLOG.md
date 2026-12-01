# Work log

Append-only. Newest entry at the bottom. Never edit or delete old entries.

Entry format:
## YYYY-MM-DD HH:MM | who (Claude or Sagar or Shreya) | phase
- Done: what was completed
- Files: files created or changed
- Result: real command output or test result (or "not run")
- Issues: problems, MOCKed parts, things that failed
- Next: the next small step

---

## 2026-11-30 | Claude | PHASE 0
- Done: initial project skeleton created from the setup prompt
- Files: CLAUDE.md, AGENTS.md, README.md, .claude/settings.json, .env.example, requirements.txt, docs/*, agent/* stubs, tests/test_schema.py
- Result: not run (no installs, no code executed during setup)
- Issues: none
- Next: Sagar creates the venv, installs requirements, and starts PHASE 1 (SIE smoke tests)

## 2026-12-01 00:50 | Claude | PHASE 0
- Done: FastAPI backend skeleton (api/) and Next.js frontend skeleton (web/), as asked by Sagar (setup work, not Phase 7 UI work)
- Files: api/__init__.py, api/main.py, web/ (create-next-app 16.4.6, React 19.3.0, TypeScript, App Router, ESLint, no Tailwind), web/app/page.tsx, web/.env.local.example, docs/DESIGN.md (API section), docs/PHASES.md (Phase 7 note)
- Result: create-next-app ran: "Skipping git initialization." and "Success! Created web". Checked: web/.git does not exist. API server, Next dev server and lint NOT run.
- Issues: create-next-app also generated web/.gitignore (contains ".env*", which also ignores web/.env.local.example) and web/AGENTS.md (Next.js agent notes). Not edited or deleted; Sagar to decide. /process, /approve return 501 (stubs, not MOCK data).
- Next: Sagar starts the backend and frontend and checks the page shows API health; then continue PHASE 0/1.

## 2026-12-01 01:10 | Claude | PHASE 0
- Done: created .venv with uv and installed requirements.txt; added ignore rules to .gitignore and web/.gitignore (Sagar asked)
- Files: .venv/ (not committed), .gitignore, web/.gitignore (added "!.env.local.example"), CLAUDE.md (Python 3.11 -> 3.12)
- Result: `uv venv --python 3.11` worked, but install failed: "sie-sdk>=0.3.4 depends on Python>=3.12". Sagar chose 3.12. Recreated .venv on CPython 3.12.13, installed sie-sdk==0.11.4, pydantic==2.14.4, fastapi deps. `python -m pytest`: "1 passed in 1.41s".
- Issues: project now needs Python 3.12+ (sie-sdk requirement).
- Next: Sagar commits; then PHASE 0 contract review and SIE API key.

## 2026-12-01 | Claude | PHASE 1
- Done: wrote SIE smoke-test scripts for Sagar to run: voice.py, extract.py, match.py (real calls); ocr.py, guard.py (TODO stubs, no model guessed); scripts/smoke/README.md with run commands. Recorded Sagar's Hindi voice result in SIE_NOTES and ticked that box in PHASES.
- Files: scripts/smoke/{voice,extract,match,ocr,guard}.py, scripts/smoke/README.md, docs/SIE_NOTES.md, docs/PHASES.md
- Result: scripts NOT run (Sagar runs them). API verified read-only: inspect.signature on installed sie-sdk 0.11.4 (SIEClient.__init__, extract, encode, score, Item/AudioInput fields) plus the SDK reference and quickstart docs pages. Voice result is Sagar's own test: whisper-large-v3-turbo, 1 clean Hindi mp4, 7/7 key items correct.
- Issues: OCR and guard models unknown (not on the docs pages read); need the "Call it" snippet from superlinked.com/models. PHASES.md still says "Current phase: PHASE 0" although Sagar said PHASE 1. Voice tested on 1 sample only.
- Next: Sagar runs extract.py and match.py, pastes output; then pastes OCR and guard snippets.

## 2026-12-01 | Claude | PHASE 1
- Done: completed ocr.py (GLM-OCR via extract, model ID optional arg) and guard.py (Qwen3Guard via chat_completions); ran the smoke tests with .venv python. Call formats checked on superlinked.com/ocr, superlinked.com/guard-content and installed sie-sdk signatures (chat_completions, extract).
- Files: scripts/smoke/{ocr,guard,match,voice,extract}.py, scripts/smoke/README.md, docs/SIE_NOTES.md, docs/PHASES.md (Current phase: PHASE 1; ticked embeddings+reranking and guard)
- Result:
  - voice.py scratch/hindi_order.mp4: run 1 failed with UnicodeEncodeError (Windows cp1252 console, script bug). Fixed with sys.stdout.reconfigure(encoding="utf-8") in all scripts. Run 2 PASSED: {'text': ' भाईयां मैंगी बारावाला बॉक्स दो भेजदो और आटा पांच किलो एक।', 'language': None, 'duration_ms': 8171}
  - extract.py (gliner_multi-v2.1): RAN, quality POOR: only "quantity 0.819 5 kg" and "item 0.861 Parle-G biscuit"; missed Maggi, 2 box, atta, oil, 3 packet.
  - match.py: bge-m3 cosine top-1 MAG-12 0.580, MAG-04 0.512. Run 1 failed: RequestError "Model 'BAAI/bge-reranker-v2-m3' not found". list_models showed it is not on Serverless; switched default to Qwen/Qwen3-Reranker-0.6B. Run 2 PASSED: MAG-12 0.999, MAG-04 0.922, BIS-PAR 0.001.
  - ocr.py: SKIPPED, scratch/chit.jpg does not exist.
  - guard.py (Qwen3Guard-Gen-4B): PASSED 3/3: Hindi Safe/None, English Safe/None, threat Unsafe/Violent.
- Issues: GLiNER extraction too weak for mixed-script orders; needs another approach (e.g. LLM with output_schema). Look-alike MAG-04 scores 0.922 on the reranker, above the 0.85 proposed threshold, so matching needs a margin rule. Reranker model changed from the planned bge-reranker-v2-m3. OCR and PDF not tested.
- Next: Sagar adds scratch/chit.jpg and runs ocr.py; decide the extraction approach; PDF smoke test.
