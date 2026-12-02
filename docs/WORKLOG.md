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

## 2026-12-01 | Claude | PHASE 1
- Done: tested LLM order extraction on SIE (scripts/smoke/extract_llm.py). Picked Qwen/Qwen3.5-4B from list_models (grammar=['json_schema']); request format from superlinked.com/docs/reference/api (response_format json_schema) + installed chat_completions signature. Recorded GLiNER as not suitable. Added top-1 + gap match rule to DESIGN.md.
- Files: scripts/smoke/extract_llm.py, docs/SIE_NOTES.md, docs/DESIGN.md
- Result: run 1 failed: RequestError "JSON Schema 'type' must be a string for this backend. Type arrays are unsupported..."; fixed unit to anyOf. Run 2 (finish_reason stop on all 3):
  - a: {"items":[{"raw_text":"मैगी 12 wala","qty":2,"unit":"box"},{"raw_text":"आशीर्वाद आटा","qty":5,"unit":"kg"},{"raw_text":"Parle-G biscuit","qty":3,"unit":"packet"},{"raw_text":"फॉर्च्यून तेल","qty":2,"unit":"litre"}]} -> 4/4
  - b: {"items":[{"raw_text":"बारावाला बॉक्स","qty":1,"unit":"box"},{"raw_text":"आटा पांच किलो","qty":1,"unit":"kg"}]} -> 0/2
  - c: {"items":[{"raw_text":"do carton maggi masala","qty":2,"unit":"carton"},{"raw_text":"ek aashirvaad atta 10 kilo wala","qty":1,"unit":"kg"}]} -> 1/2
  - Total 5/8. Scored as correct only if product identifiable AND qty AND unit right.
- Issues: score is poor on the Hindi voice transcript (demo case c02): Maggi name dropped and दो read as 1. Pack size vs ordered qty confused (qty 1 + unit kg for "one 5 kg / 10 kilo pack"). STOPPED as instructed; no external LLM used. Extraction box in PHASES.md NOT ticked.
- Next: Sagar decides: try a bigger SIE model (e.g. Qwen/Qwen3.8-27B-FP8, also json_schema), add a pack_size field to the schema, or improve the prompt with examples.

## 2026-12-01 | Claude | PHASE 1
- Done: re-ran LLM extraction with the bigger SIE model and, as a comparison, with Groq (Sagar added the Groq key to .env; key not read or printed). New script scripts/smoke/extract_groq.py (httpx, already installed; reuses prompt/schema/inputs from extract_llm.py). Groq request format from console.groq.com/docs/structured-outputs.
- Files: scripts/smoke/extract_groq.py, docs/SIE_NOTES.md, docs/PHASES.md (ticked Structured extraction)
- Result (same prompt and schema for both, scored: product identifiable AND qty AND unit):
  - SIE Qwen/Qwen3.8-27B-FP8: 8/8. a: [मैगी 12 wala 2 box, आशीर्वाद आटा 5 kg, Parle-G biscuit 3 packet, फॉर्च्यून तेल 2 लीटर]; b: [मैंगी बारावला बॉक्स 2 box, आटा पांच किलो 1 null]; c: [maggi masala 2 carton, aashirvaad atta 10 kilo wala 1 null]. finish_reason stop on all.
  - Groq openai/gpt-oss-20b: 6/8. b: [बारावाला बॉक्स 2 box, आटा पांच किलो 1 kilo] (Maggi name dropped; '1 kilo' wrong). a and c fully correct.
- Issues: only 3 inputs tested. 27B output units are not normalised (लीटर vs litre); needs a small unit map in extract.py. Latency and cost not measured. extract_llm.py default model is still Qwen/Qwen3.5-4B (pass the 27B ID as argument).
- Next: Sagar decides the extraction model (recommend SIE Qwen3.8-27B-FP8, keeps extraction on SIE); then OCR test with scratch/chit.jpg and PDF smoke test.

## 2026-12-01 | Claude | PHASE 1
- Done: ran OCR on scratch/chit.png (3 models) and PDF on scratch/po.pdf. ocr.py now accepts .png (passes the path; SDK converts to JPEG). New scripts/smoke/pdf.py (docling via extract with Item(document=...)).
- Files: scripts/smoke/ocr.py, scripts/smoke/pdf.py, docs/SIE_NOTES.md, docs/PHASES.md (ticked Handwritten chit)
- Result:
  - Ground truth (read by Claude from the image): Maggi 12 wala dibba 2, Atta 5 kilo 3, Parle-G bada pack 1, Fortune tel 1L 2, Maggi 4 pack 5.
  - zai-org/GLM-OCR (48 s): "हात 12 पाचा सोडा / 3 पाचा 5 पाचा / Parcle-Gr प्रस्तान / Fortune प्रस्तान / पाचा 4 Pack", qty 2,3,1,2,5. Devanagari unusable.
  - lightonai/LightOnOCR-2-1B: Devanagari turned into LaTeX letters ($\mathcal{H}...$), qty column shifted one row. Unusable.
  - lightonai/LightOnOCR-3-4B (1st try: SIEConnectionError getaddrinfo failed = local DNS glitch; 2nd try OK): rows "मैगी 12 बाला सोबी | 2", "आटा 5 किलो | 3", "Poodle-6 बड़ा पैक | 1", "fortune देन 1 L | 2", "मैगी 4 Pack | 5". All 5 qty correct and aligned; ~4/5 products identifiable (Parle-G misread as Poodle-6).
  - pdf.py: run 1 DNS failure; run 2 docling -> ServerError "all_items_failed"; run 3 docling:ocr -> ServerError "all_items_failed". STOPPED after 2 retries.
- Issues: PDF not working on SIE; cause unknown. OCR tested on 1 photo only; Parle-G misread needs the matcher (and possibly the LLM step) to recover. PDF box NOT ticked.
- Next: Sagar decides PDF path: ask SIE support / check docs for the docling result format, or convert PDF pages to images and use LightOnOCR-3-4B (needs a PDF->image library = new dependency, ask first).

## 2026-12-01 | Claude | PHASE 1
- Done: added pypdf (approved by Sagar) to requirements.txt and installed it in .venv (pypdf==7.2.0). New scripts/smoke/pdf_text.py reads the PDF text layer page by page. Checked docling in list_models (one call, no docling PDF retry).
- Files: requirements.txt, scripts/smoke/pdf_text.py, docs/SIE_NOTES.md, docs/DESIGN.md (PDF = text layer first), docs/PHASES.md (ticked PDF)
- Result: pdf_text.py scratch/po.pdf -> "Pages: 1", rows: "1 Maggi 12 wala box (masala) 6 box", "2 Aashirvaad atta 5 kg 10 bag", "3 Parle-G biscuit big pack 4 carton", "4 Fortune sunflower oil 1 litre 12 pouch", "5 Pillsbury chakki atta 5kg 5 bag". 5/5 rows with item text and qty intact. list_models: docling and docling:ocr both state=available, loaded=False, inputs [document, image], last_error None (yet the 2 earlier calls failed with all_items_failed).
- Issues: PDF text step is pypdf, not SIE. Only works for PDFs with a text layer; scanned PDFs need OCR (later, if time). Title line merged with subtitle ("PURCHASE ORDERSynthetic"), harmless.
- Next: all PHASE 1 boxes ticked; Sagar reviews SIE_NOTES and decides whether PHASE 1 exit criteria are met, then PHASE 2.

## 2026-12-01 | Claude | PHASE 1 (audit)
- Done: strict audit of PHASES.md, files, extraction evidence, safety and docs consistency. No scripts re-run except pytest.
- Files: docs/PHASES.md (UNTICKED "Structured extraction": recorded evidence covers only 3 inputs a-c; the required 4th input d (PO rows, pack-size trap) was never run, and the audit rule said not to re-run. TICKED "Repo skeleton created": all skeleton files exist + 2026-11-30 entry), docs/WORKLOG.md
- Result:
  - Evidence OK for: Hindi voice (voice.py output recorded), chit OCR (ocr.py, LightOnOCR-3-4B rows recorded), PDF (pdf_text.py 5/5 rows recorded, pypdf not SIE), embeddings+rerank (match.py output recorded), guard (guard.py 3/3 recorded).
  - Files: all 22 listed files exist; web/.git absent; scratch/ = chit.png, hindi_order.mp4, po.pdf.
  - pytest: "1 passed in 2.11s".
  - .gitignore: has .env, .venv/, .env.local, __pycache__/, .pytest_cache/; node_modules and .next only as web/node_modules/ and web/.next/; scratch/ NOT present.
  - "sk-sie" found in: web/.env.local (content not read or printed).
  - settings.json deny rules for git, gh, ./.env, ./.env.local present; AGENTS.md no-git rules present; CLAUDE.md imports AGENTS.md.
  - CONTRACT.md Version: 1. DESIGN.md: thresholds PROPOSED + top-1 AND gap rule present.
- Issues:
  - HIGH: an SIE key appears to be in web/.env.local (frontend). If its variable name starts with NEXT_PUBLIC_, Next.js ships it to the browser. Sagar must check, remove it from web/, and rotate the key if it was exposed.
  - Process: PHASE 1 work done while PHASE 0 exit criteria (contract agreed, Shreya tasks, key stored) are unticked.
  - extract_llm.py default model is still Qwen/Qwen3.5-4B (the 5/8 model); the 8/8 result needs the 27B ID as argument.
  - scripts/smoke/README.md does not list extract_llm.py, extract_groq.py, pdf.py, pdf_text.py.
  - SIE_NOTES.md: line 9 still says env var names TODO (they are SIE_API_KEY / SIE_BASE_URL, line 25); line 43 has a broken "$<tab>extcircled" escape.
  - Several WORKLOG entries lack the HH:MM time required by the entry format.
  - .claude/settings.json Read deny covers ./.env.local only at repo root, not web/.env.local; Read deny does not block shell commands.
  - Claude edited .gitignore and web/.gitignore on 2026-12-01 at Sagar's explicit request, which AGENTS.md otherwise forbids.
- Next: Sagar fixes web/.env.local; runs input d on the 27B model (with approval) to decide the extraction box; closes PHASE 0 items.

## 2026-12-01 | Claude | PHASE 1
- Done: cleanup + input d extraction test + Groq docs (authorized by Sagar). extract_llm.py default model -> Qwen/Qwen3.8-27B-FP8 (the 8/8 ID in SIE_NOTES) and new optional input_text_file argument. settings.json: added deny Read(./web/.env.local), Read(./web/.env). smoke README lists all 9 scripts. SIE_NOTES line 9 env var names filled (SIE_API_KEY, SIE_BASE_URL); line 43 broken "$<tab>extcircled" fixed. .env.example: LLM_API_KEY -> GROQ_API_KEY. AGENTS.md: data/network rule now names "SIE and Groq". DESIGN.md: new "Model roles" section (Groq model for reply = TODO).
- Files: scripts/smoke/extract_llm.py, scripts/smoke/README.md, .claude/settings.json, docs/SIE_NOTES.md, .env.example, AGENTS.md, docs/DESIGN.md, docs/PHASES.md (ticked Structured extraction)
- Result: input d = the 5 rows from `pdf_text.py scratch/po.pdf`, one run of extract_llm.py with Qwen/Qwen3.8-27B-FP8, finish_reason stop:
  {"items": [{"raw_text": "Maggi 12 wala box (masala)", "qty": 6, "unit": "box"}, {"raw_text": "Aashirvaad atta 5 kg", "qty": 10, "unit": "bag"}, {"raw_text": "Parle-G biscuit big pack", "qty": 4, "unit": "carton"}, {"raw_text": "Fortune sunflower oil 1 litre", "qty": 12, "unit": "pouch"}, {"raw_text": "Pillsbury chakki atta 5kg", "qty": 5, "unit": "bag"}]}
  -> 5/5 rows correct; trap handled (5 kg kept in raw_text, qty 10 bag). Extraction total for 27B: 13/13 items on 4 inputs.
  - Groq record: extract_groq.py was run once on 2026-12-01 with openai/gpt-oss-20b: 6/8 on inputs a-c (already in SIE_NOTES "Limits, errors, gotchas" and the WORKLOG entry of that run).
  - "sk-sie" search (excluding root .env, .venv, node_modules, .next): see reply; checked after Sagar's fix.
- Issues: CLAUDE.md has no own rule about data services (it imports AGENTS.md), so it was not changed; the AGENTS.md rule applies through the import. extract_groq.py reads LLM_API_KEY or GROQ_API_KEY, so it still works after the .env.example rename. Extraction tested on 4 inputs only.
- Next: Sagar verifies web/.env.local is clean and runs the git checks; then decide PHASE 0 items and start PHASE 2.

## 2026-12-01 | Claude | PHASE 2
- Done: Current phase set to PHASE 2 (approved by Sagar). Implemented agent/config.py (model IDs, make_client, SIE_BASE_URL optional, 600 s read timeout), agent/sie_utils.py (retry only on SIEConnectionError = DNS/connection/timeout, 3 attempts, 1 s/2 s backoff; optional disk cache when SIE_CACHE=1 in .cache/sie/, errors never cached), agent/ingest.py (ingest(), IngestResult, detect_format, guess_language HEURISTIC, NeedsOcrFallback, html_table_to_text), agent/extract.py (extract_order / extract_order_timed, json_schema on Qwen/Qwen3.8-27B-FP8, one retry on invalid output, ExtractionError), agent/schema.py (+ExtractedItem, +ExtractedOrder, internal), scripts/dev/ingest_extract.py, tests/test_phase2_offline.py, tests/test_live_phase2.py. No Groq, no new dependency.
- Files: agent/config.py, agent/sie_utils.py, agent/ingest.py, agent/extract.py, agent/schema.py, scripts/dev/ingest_extract.py, tests/test_phase2_offline.py, tests/test_live_phase2.py, docs/PHASES.md, docs/SIE_NOTES.md
- Result:
  - Offline: "22 passed, 4 skipped" (4 skipped = live tests). Fake SIE responses labelled MOCK.
  - Live run 1: 1 passed (pdf), 3 failed with UnicodeEncodeError in the test's print (Windows cp1252; test bug). Also seen: OCR rows joined by literal "\r\n" characters -> fixed in html_table_to_text (+ MOCK test).
  - Live retry 1: 3 passed, 1 failed: input a gave "आशीर्वाद आटा 5 kg" qty 1 (my pack-size prompt line over-applied). Prompt changed: weight is pack size only when a separate count exists; raw_text must not be translated.
  - Live retry 2 (final): "4 passed in 24.29s". a: 2 box / 5 kg / 3 packet / 2 लीटर; b: मैंगी बारावाला बॉक्स 2 box, आटा पांच किलो 1; c: qty 2,3,1,2,5 (OCR text: मैगी 12 बाला पिसबी, आटा 5 किलो, Poodle-6 बड़ा पैक, fortune देन 1 L, मैगी 4 Pack); d: 6 box, 10 bag (Aashirvaad atta 5 kg), 4 carton, 12 pouch, 5 bag.
  - Ticked PHASE 2: ingest box, tests box. NOT ticked: extract box (it names date and amount; neither is extracted).
- Issues: extract box wording needs date/amount or a scope change (Sagar decides). Units not normalised ("लीटर"). OCR text not deterministic and misreads Parle-G; matching must recover it. Disk cache (SIE_CACHE=1) was NOT exercised live. Prompt was tuned during this run against the same 4 test inputs, so the 4/4 is optimistic; needs fresh inputs from Shreya. Final-run latencies not captured.
- Next: Sagar adds .cache/ to .gitignore; decide date/amount scope; Shreya's catalogue for PHASE 3.
