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

## 2026-12-04 18:15 | Claude | PHASE 4
- Done: PHASE 4 started on Sagar's explicit instruction (PHASES.md "Current phase" still says PHASE 2; PHASE 3 match.py is not done). agent/customer.py: load_customers, resolve_customer (ID token C\d{3} first; then whole shop name, case/punctuation-insensitive; then difflib ratio >= 0.85 over word windows; ties or no hit -> None). agent/decide.py: load_catalogue, parse_last_payments (strict "late N/M", M in 3|4, N <= M), order_value, decide() with rule constants (PENDING_INVOICE_HOLD_AT=3, CREDIT_HOLD order_value > credit_limit - outstanding, LATE_PAYMENT_HOLD_AT=2, NEEDS_APPROVAL map) and rule-6 priority ask -> hold -> out_of_stock -> partial -> accept. schema.py: +Customer, +CatalogueItem, +DecisionItem, +DecisionResult (internal). CONTRACT.md: added reply_language mapping line (hi/hi-en -> hi, en -> en). c05.json reply_language en -> hi.
- Files: agent/customer.py, agent/decide.py, agent/schema.py, tests/test_customer.py, tests/test_decide.py, docs/CONTRACT.md, cases/expected/c05.json, docs/PHASES.md
- Result: new tests failed first (ImportError, modules missing), then "45 passed in 0.92s" (customer + decide). Full offline suite: "67 passed, 4 skipped in 3.23s" (4 skipped = live Phase 2 tests). decide() reproduces decision, item list and needs_approval of c01..c05 from their own expected items. c01..c05 all follow the new reply_language mapping.
- Issues: "order value cap" was requested but rules.md has no such rule; not implemented. Partial convention (from c05.json): items keep the REQUESTED qty (50), the reason states shipped/short. needs_approval: false for ask (c03), hold (c04), out_of_stock (no case; rules.md rule 7 says false). Unknown customer -> ask (Sagar's instruction; rules.md section 9 item 4 still open). Unreadable last_payments -> hold "payment history unreadable". An unknown ID token in text (e.g. C999) returns None without falling back to shop name. rules.md rule 8 (mixed Hinglish "language that makes the reply clearest") differs from the new CONTRACT mapping hi-en -> hi; Shreya should align rules.md. CONTRACT version not bumped (Sagar asked for one line only). Rule 8 and reply text are Phase 5, not in decide.py.
- Next: PHASE 3 match.py (outputs DecisionItem-compatible items), then wire resolve_customer + decide into the pipeline.

## 2026-12-04 18:40 | Claude | PHASE 5
- Done: PHASE 5 on Sagar's instruction (PHASES "Current phase" line still says PHASE 2; PHASE 3 match.py not done). agent/guard.py: check_text (Qwen/Qwen3Guard-Gen-4B, same call as scripts/smoke/guard.py, with_retry on SIEConnectionError only, fail closed: only label 'Safe' passes, any exception -> passed=False + error, never raises). agent/reply.py: load_templates (parses data/reply_templates.md at runtime, template 1..5 -> accept/partial/hold/ask/out_of_stock), render_reply / build_reply(strict) with FALLBACK texts (written by Claude, labelled in code) when a template/value is missing, check_business_rules (never-send rules 1-8 and 10 + placeholders + language + decision consistency; rule 9 left to the guard), finalize_reply (withholds on any violation or guard fail; never changes decision/needs_approval), check_incoming. schema.py: +DecisionItem.candidates (optional, default []), +GuardResult, +ReplyDraft. No LLM writes reply text; no Groq.
- Files: agent/guard.py, agent/reply.py, agent/schema.py, tests/test_guard.py, tests/test_reply.py, tests/test_live_phase5.py, docs/SIE_NOTES.md, docs/PHASES.md
- Result: offline "121 passed, 5 skipped in 1.21s" (5 skipped = live tests). Live RUN_LIVE=1 tests/test_live_phase5.py: "1 passed in 5.17s": Hindi partial / English hold / English ask replies Safe (1161, 463, 474 ms), threat Unsafe (410 ms). SIE guard is MOCKed in offline tests (labelled MOCK).
- Issues: c03 expected JSON has no candidates, so the c03 reply uses the generic FALLBACK ask (no brand names) until match.py fills DecisionItem.candidates. reply_templates.md has no placeholder for shop name, prices or amounts, so replies do not include them. No template for ask when the item is not_found or the customer is unknown (FALLBACK used). Partial/out_of_stock templates are per product, so multi-item replies repeat the template per item (closing sentence repeats). Business checks are regex/keyword based (English + Hindi): rule 5 only catches "N available"/"N उपलब्ध है"/"supply|send|ship N" phrasings; rule 3/10 number provenance is conservative (any number not from the order's data is a violation). Box "needs_approval is set whenever money is committed; approval step exists" NOT ticked: needs_approval is set in decide.py but no approval step exists yet (api /approve is 501).
- Next: PHASE 3 match.py (must output candidates for ambiguous items); approval step; pipeline wiring (check_incoming on input, finalize_reply on output).

## 2026-12-04 19:10 | Claude | PHASE 3
- Done: agent/match.py implemented (was a docstring stub). normalise (lowercase, drop spaces/punctuation/symbols, chandrabindu -> anusvara, nukta dropped via NFD); build_index (one document per name_en, name_hi, alias; exact map normalised doc -> codes; one reranker text per item = name_en; name_hi; aliases); step 1 exact (1 item -> matched 1.0, 2+ items -> ambiguous); step 2 BAAI/bge-m3 dense cosine (catalogue embedded once per process, disk cache only with SIE_CACHE=1) -> top 5 distinct items -> Qwen/Qwen3-Reranker-0.6B; classify: matched only if top1 >= TOP_MIN and top1 - top2 >= GAP_MIN, ambiguous if gap smaller, not_found if top1 < TOP_MIN; candidates = top 3 always (exact hits also run SIE to fill them); SIE errors after with_retry -> MatchError. raw_text sent unchanged (pack size kept, qty never added). config.py: +TOP_MIN 0.85, +GAP_MIN 0.05 (starting values, not calibrated; GAP_MIN 0.50 rejected because the Phase 1 correct messy match had gap 0.077 on the 0..1 reranker scale). schema.py: +MatchCandidate, +MatchResult. scripts/dev/calibrate_match.py added.
- Files: agent/match.py, agent/config.py, agent/schema.py, scripts/dev/calibrate_match.py, tests/test_match.py, tests/test_live_phase3.py, docs/PHASES.md, docs/SIE_NOTES.md
- Result:
  - Offline: "137 passed, 11 skipped in 1.34s" (11 skipped = live tests). SIE MOCKed in tests/test_match.py (16 tests).
  - Calibration (live, 31 rows): before TOP_MIN 0.85 / GAP_MIN 0.05: 16/31 = 51.6% (hinglish 6/13, hi 6/9, en 4/9), 0 wrong confident. Grid best (0 wrong confident, then accuracy): 16 tied pairs, TOP_MIN 0.70-0.99 with GAP_MIN 0.01-0.02; chosen (most cautious) TOP_MIN 0.99 / GAP_MIN 0.02: 18/31 = 58.1% (hinglish 7/13, hi 6/9, en 5/9), 0 wrong confident. NOT written to config (Sagar confirms first). All 13 remaining wrong rows are correct-item-top-1 but came out ambiguous because a same-brand look-alike scores 0.99-1.000.
  - Live tests/test_live_phase3.py: "1 failed, 5 passed". FAILED: 'Poodle-6' -> not_found (all scores <= 0.001), spec wanted Parle-G or ambiguous among Parle-G. Passed: 'आटा 5 किलो' ambiguous [ATW-05 1.000, PAT-05 1.000, FOR-10 0.999]; 'Parde-G' ambiguous [PAR-250 0.977, PAR-100 0.967]; shampoo not_found; 'Maggi 12 wala box' matched MAG-12 (exact); 'मैंगी बारावाला बॉक्स' ambiguous [MAG-12 1.000, MAG-04 0.993].
- Issues: Reranker saturation (see SIE_NOTES) caps accuracy at 58% without wrong confident matches; the demo messy voice case (c02, expected MAG-12 accept) will come out ambiguous -> ask with the current design. Box "Messy case 'Maggi 12 wala box' matches correctly" NOT ticked: the literal string matches only through the exact-alias step; the real messy transcript is ambiguous. Exit item "thresholds recorded in DESIGN.md" not done: DESIGN.md was not in the allowed files. Field mismatch: MatchResult.candidates is a list of MatchCandidate objects; DecisionItem.candidates (decide/reply) is a list of item_code strings -> pipeline must map, and should pass only the close candidates (within GAP_MIN of top-1) or the ask reply will also offer e.g. FOR-10 (10 kg) for 'आटा 5 किलो'. No prompts, data or expected files changed.
- Next: Sagar decides thresholds and whether to try a fix for look-alikes (options in the report: pack-size consistency check, Qwen3-Reranker-4B, rerank per document instead of joined names, cosine as tie-break); record thresholds in DESIGN.md; then PHASE 6.

## 2026-12-04 21:48 | Claude | PHASE 3
- Done: PHASE 3b look-alike fix in agent/match.py, models unchanged. pack_numbers (digits incl. Devanagari, Hindi/Hinglish/English number words 1-20, 25, 30, 50, 100, 1000, 'ढाई सौ' = 250, 'पांच सौ' = 500, glued suffix वाला/wala; qty removed only when equal to qty AND next to a count unit like box/बॉक्स). Index: item_numbers and item_tokens per item. After the reranker: not_found if top-1 < TOP_MIN; plausible = score >= TOP_MIN; pack filter (keep items containing ALL query pack numbers, never empty); filter to 1 -> matched 'pack'; reranker gap among survivors (or whole shortlist if nothing filtered) -> 'rerank'; lexical tie-break on brand/product words (units and catalogue-unknown stop tokens ignored; winner must be in reranker top-2) -> 'lexical'; cosine tie-break only if the lexical tie is partial (a full tie means the query names no distinguishing word, e.g. 'आटा 5 किलो') -> 'cosine'; else ambiguous with survivors only. Exact alias hits no longer call SIE (candidates = [item]). Matched -> candidates = [winner]; not_found -> top 3. MatchResult.decided_by added. config.py: LEX_GAP, COS_GAP added and thresholds written after calibration (0 wrong confident): TOP_MIN 0.95, GAP_MIN 0.2, LEX_GAP 0.25, COS_GAP 9.0 (= off).
- Files: agent/match.py, agent/config.py, agent/schema.py, scripts/dev/calibrate_match.py, tests/test_match.py, tests/test_live_phase3.py, docs/PHASES.md, docs/SIE_NOTES.md
- Result:
  - Calibration re-run before the change reproduced the same 13 wrong rows (18/31).
  - Calibration after (live): with starting values TOP_MIN 0.85 / GAP_MIN 0.05 / LEX_GAP 0.25 / COS_GAP 0.03: 31/31 = 100% (hinglish 13/13, hi 9/9, en 9/9), 0 wrong confident; decided by exact 9, pack 8, lexical 5, rerank 3, ambiguous 3, not_found 3. Grid 750 combos: 330 tie at 31/31 with 0 wrong confident; most cautious chosen TOP_MIN 0.95 / GAP_MIN 0.2 / LEX_GAP 0.25 / COS_GAP 9.0 -> 31/31 (exact 9, pack 10, lexical 5, rerank 1, ambiguous 3, not_found 3).
  - Live tests/test_live_phase3.py: "6 passed in 8.51s": 'आटा 5 किलो' ambiguous [ATW-05, PAT-05]; 'Poodle-6' not_found; 'Parde-G' ambiguous [PAR-250, PAR-100]; shampoo not_found; 'Maggi 12 wala box' exact MAG-12; 'मैंगी बारावाला बॉक्स' matched MAG-12 by pack.
  - Offline: "164 passed, 11 skipped in 1.90s" (tests/test_match.py 43).
- Issues: 100% is optimistic: the checks were designed while looking at the same 31 calibration rows, and 9 of the 31 rows are exact copies of catalogue aliases. Needs fresh queries (Shreya) for an honest number. Lexical step depends on catalogue wording (a brand spelt differently from every alias gets no lexical credit). Roman 'do' and Hindi 'दो' are number words (2) and also mean 'give'; the extractor removes 'bhej do' fillers, but a leftover could block the pack filter (it then falls back to ambiguous, never a wrong match). DESIGN.md thresholds not updated (file not in the allowed list).
- Next: Sagar records thresholds in DESIGN.md; Shreya adds fresh matching queries; then PHASE 6.

## 2026-12-04 22:00 | Claude | PHASE 6
- Done: agent/pipeline.py process_case (ingest -> check_incoming -> extract -> customer (sender id first, else resolve_customer) -> match_items -> decide -> finalize_reply; one SIE client per case; candidates passed to decide/reply only for ambiguous items, as item codes; EXPECTED_ERRORS -> 'ask' naming the step; incoming guard fail -> hold 'message failed safety check'; extra fields timings_ms, order_value, reply_violations when present). agent/approval.py (.cache/approvals.json + .cache/committed_orders.jsonl; register/approve/reject/get/list_pending; only pending -> approved/rejected; hold/ask/out_of_stock never approvable; commit written once per case even after a crash; UTC timestamps). scripts/run_cases.py (photo first, MISSING for absent inputs, writes cases/actual, registers approvals, runs eval/evaluate.py). scripts/dev/holdout_match.py. cases/senders.json = {"c02": "C001"} (voice note cannot name the shop; id from cases/expected/c02.json).
- Files: agent/pipeline.py, agent/approval.py, scripts/run_cases.py, scripts/dev/holdout_match.py, cases/senders.json, cases/actual/c01.json, c04.json, c05.json (generated), tests/test_pipeline.py, tests/test_approval.py, tests/test_live_phase6.py, docs/PHASES.md, docs/SIE_NOTES.md
- Result:
  - Offline: "190 passed, 14 skipped in 8.64s" (SIE MOCKed in tests/test_pipeline.py).
  - Live scripts/run_cases.py: c02, c03 MISSING. c01 accept (MAG-12 x2, COL-250 x3), c04 hold (PAR-100 x10, TAT-01 x5; 3 pending invoices + late 2/4), c05 partial (MAG-12 x50). Eval: c01 FAIL reply_language expected 'hi' got 'en'; c02 FAIL actual missing; c03 FAIL actual missing; c04 PASS; c05 FAIL reply_language expected 'hi' got 'en'. "Total: 1/5, Score: 20.0%". Decisions, items, qty and needs_approval match expected on all 3 run cases.
  - Live RUN_LIVE=1 tests/test_live_phase6.py: "3 passed in 16.50s".
  - holdout_match.py: data/matching_holdout.csv does not exist (exit 0).
- Issues: reply_language failures come from agent/ingest.py guess_language (HEURISTIC: Devanagari -> 'hi', else 'en'), which reports Roman Hinglish as 'en', so input_language 'hi-en' never occurs. Needs a change in ingest.py (not allowed in this task; Sagar decides). Nothing was changed to make cases pass. On a step failure the case gets no reply_message (a person must reply). Ingest failure before any text -> reply_language default 'en'. 'Pipeline runs end to end on all 5 demo cases' NOT ticked (c02 voice and c03 photo inputs do not exist yet).
- Next: Sagar decides the Hinglish detection fix in ingest.py; record c02 voice and c03 photo; rerun scripts/run_cases.py.

## 2026-12-04 23:02 | Claude | PHASE 6
- Done: bug fix in agent/ingest.py guess_language: returns 'en', 'hi' or 'hi-en' (HEURISTIC, pure). Devanagari words present -> 'hi' if Latin words (2+ letters) are <= 20% of all words, else 'hi-en'. Roman only -> 'hi-en' if 2+ distinct Hinglish markers or 1 strong marker (bhaiya, bhai, namaste, chahiye, wala, wali, wale), else 'en'. English-common words (do, to, me, is, are, so, the, no, in) are not markers. New tests/test_ingest.py (11 tests). Nothing else changed to make cases pass.
- Files: agent/ingest.py, tests/test_ingest.py
- Result:
  - tests/test_ingest.py: "11 passed". Full offline: "3 failed, 198 passed, 14 skipped". The 3 failures are old tests asserting the old behaviour, in files not allowed in this task: tests/test_phase2_offline.py::test_guess_language_heuristic ('Bhaiya 2 box मैगी' expected 'hi', now 'hi-en'; 'bhaiya do carton maggi' expected 'en' known limit, now 'hi-en'), tests/test_pipeline.py::test_accept_happy_path (expects input_language 'en' for 'Namaste bhaiya ...', now 'hi-en'), tests/test_pipeline.py::test_devanagari_input_gets_hindi_reply (Devanagari order + Roman sign-off 'Sharma General Stores' = 3 of 8 words Latin, expected 'hi', now 'hi-en'; reply_language still 'hi').
  - Live scripts/run_cases.py: c01 PASS, c02 FAIL (input missing), c03 FAIL (input missing), c04 PASS, c05 PASS. "Total: 3/5, Score: 60.0%". c01 and c05 now hi-en -> reply in Hindi; c04 stays en.
- Issues: the 3 outdated test assertions need Sagar's OK to update. The voice transcript test line is rebuilt from WORKLOG fragments (full transcript not stored). The full Whisper transcript may contain Roman words; if more than 20% it becomes 'hi-en' (reply language stays 'hi' either way).
- Next: Sagar approves updating the 3 old test assertions; record c02 voice and c03 photo; rerun scripts/run_cases.py.

## 2026-12-04 23:16 | Claude | PHASE 6
- Done: updated the 3 test assertions that encoded the old guess_language behaviour (Sagar approved). tests/test_phase2_offline.py::test_guess_language_heuristic: 'Bhaiya 2 box मैगी' hi -> hi-en; 'bhaiya do carton maggi' en -> hi-en ('known limit' comment removed). tests/test_pipeline.py::test_accept_happy_path: input_language en -> hi-en AND reply_language en -> hi (the old line asserted 'en'; with hi-en input the CONTRACT mapping gives 'hi'). tests/test_pipeline.py: test_devanagari_input_gets_hindi_reply renamed test_devanagari_order_with_roman_signoff_gets_hindi_reply, input_language hi -> hi-en, reply_language stays 'hi'. No other assertion changed, nothing deleted or skipped, no agent/ code changed.
- Files: tests/test_phase2_offline.py, tests/test_pipeline.py
- Result: offline "201 passed, 14 skipped in 7.15s". scripts/run_cases.py eval: c01 PASS, c02 FAIL (input missing), c03 FAIL (input missing), c04 PASS, c05 PASS; "Total: 3/5, Score: 60.0%".
- Issues: none new. c02 voice and c03 photo inputs still missing.
- Next: record c02 voice and c03 photo; rerun scripts/run_cases.py.

## 2026-12-04 23:45 | Claude | PHASE 7
- Done: api/main.py wired to the pipeline: GET /health, GET /customers (id + name only), POST /process (file or text, optional customer_id; .cache/uploads/<id>/, case_id live-<8 hex>), POST /demo/{case_id} (cases/inputs + cases/senders.json), GET /cases, GET /cases/{case_id}, POST /approve/{case_id} (409 on state-machine refusal, 404 unknown, returns committed order line), POST /reject/{case_id}. Results saved to .cache/results/ (cases/actual read only). Errors always JSON {"error": ...}, catch-all 500 shows only the exception type. CORS http://localhost:3000 only. web/: app/page.tsx (demo buttons c01..c05, upload/paste panel, customer select from /customers, loading state, red error box, cases list), components/ResultPanel.tsx (decision badge, reason, facts, items table with names, reply bubble or 'withheld' box, Approve/Reject only when pending, 'Needs a human to follow up, nothing to approve' for hold/ask/out_of_stock, committed order line, raw JSON <details>), lib/api.ts (NEXT_PUBLIC_API_URL, default http://localhost:8000; keysToCamel/keysToSnake), lib/caseConvert.ts, app/page.module.css (plain CSS). app/layout.tsx: removed next/font/google (it downloads fonts from Google at build time, an external network call), title 'Munim'. web/.env.example with NEXT_PUBLIC_API_URL only. docs/DESIGN.md API section, README 'How to run'.
- Files: api/main.py, tests/test_api.py, web/app/page.tsx, web/app/layout.tsx, web/app/page.module.css, web/components/ResultPanel.tsx, web/lib/api.ts, web/lib/caseConvert.ts, web/.env.example, docs/DESIGN.md, README.md
- Result:
  - tests/test_api.py: 19 passed (pipeline MOCKED, temp stores). Full offline: "220 passed, 14 skipped, 1 warning" (warning = starlette TestClient/httpx deprecation in the installed library).
  - web: eslint clean after fixing one react-hooks/set-state-in-effect error; "npm run build": Compiled successfully, TypeScript OK, routes / and /_not-found static.
  - Live (uvicorn on port 8765, started and stopped by a script): GET /health {"status":"ok"}; POST /demo/c01 8.5 s -> accept, C001, hi-en -> reply hi, needs_approval true, guard_passed true, approval_status pending, items MAG-12 x2, COL-250 x3; GET /cases lists c01, c04, c05; POST /demo/c03 -> 404 {"error":"input for c03 is missing in cases/inputs/"}.
  - grep for SIE_API_KEY / GROQ_API_KEY / sk-sie in web/app, web/components, web/lib, web/.env.example: no match.
- Issues: the browser UI itself was NOT opened or clicked (only compiled and linted), so PHASES Phase 7 'Simple UI' box NOT ticked. web/.env.local exists and is loaded by next build; it was not read. web/.env.local.example (Phase 0) and the new web/.env.example both exist with the same line. No auth and no file locking on .cache/approvals.json (single-user local demo). The api returns order_value and timings_ms (extra, not in CONTRACT).
- Next: Sagar opens the UI (uvicorn + npm run dev) and clicks through c01 approve, c04 hold, a pasted order; then tick Phase 7; Shreya writes the demo script.

## 2026-12-06 14:55 | Claude | PHASE 8
- Done: submission prep (docs only, no agent/api/web/data/cases change). LICENSE (MIT 2026, Sagar Jain and Shreya Jain; surname given by Sagar). README.md rewritten (pitch, permission line, hackathon, how it works, SIE models from code, results, how to run, demo cases, limitations, closest products TODO, license). docs/DESIGN.md thresholds section updated from agent/config.py. docs/DEMO_SCRIPT.md (3 min; c02/c03 lines are EXPECTED behaviour, not run). requirements.txt: added httpx==0.29.0. docs/FINAL_CHECK_2026-12-06.md (hygiene). PHASES: Current phase PHASE 8, open boxes listed with reasons; nothing new ticked.
- Files: LICENSE, README.md, docs/DESIGN.md, docs/DEMO_SCRIPT.md, docs/FINAL_CHECK_2026-12-06.md, requirements.txt, docs/PHASES.md, docs/WORKLOG.md
- Result: scripts/run_cases.py live: c01 PASS, c02 FAIL (missing), c03 FAIL (missing), c04 PASS, c05 PASS, "Total: 3/5", "Score: 60.0%". Holdout not run (data/matching_holdout.csv missing). Offline pytest "220 passed, 14 skipped, 1 warning". Secret scan: only mentions of the word and one fake test string; no real key found outside the excluded env files.
- Issues: c02/c03 inputs missing; README closest-product TODO; web/.env.local not checked (not read); c03 expected customer C001 but no sender entry for c03; CONTRACT example hold with needs_approval true differs from rules; existing requirements lines unpinned.
- Next: Sagar/Shreya add c02/c03 inputs and rerun run_cases.py; Shreya fills closest products; browser click-through of the UI; rehearse the demo; submit.

## 2026-12-07 | Claude | PHASE 8
- Done: wrote data/matching_holdout.csv (15 new queries: 5 en, 5 hi, 5 hinglish; 11 single items, 2 ask, 2 not_found; none copies a catalogue alias or a matching_queries.csv row; Sagar asked for it). Filled the README "Closest existing products" TODO: Bizom WhatsApp Ordering Bot plus the Bizom x SquadStack.ai voice agent (CXOToday, 25 Nov 2026), with links; only claims checked on those two pages. PHASES Phase 8 note updated.
- Files: data/matching_holdout.csv, README.md, docs/PHASES.md, docs/WORKLOG.md
- Result: holdout CSV parses with 15 rows (python csv check). holdout_match.py NOT run (needs a live SIE call). run_cases.py NOT rerun with the new c02/c03 inputs.
- Issues: web calls to bizom.com and cxotoday.com were made for the comparison (Sagar asked for links). One `git status` was run by mistake, against AGENTS.md; nothing was changed. README Results section is now stale (holdout and c02/c03 lines).
- Next: run scripts/dev/holdout_match.py and scripts/run_cases.py, then update README Results; Shreya reviews the closest-product text.

## 2026-12-07 | Claude | PHASE 8 (test run)
- Done: ran scripts/run_cases.py (live) with all 5 inputs present (c02.wav, c03.jpg) and scripts/dev/holdout_match.py (live, config values, no tuning) in .venv. No code changed.
- Result: eval "Total: 3/5, Score: 60.0%": c01 PASS, c04 PASS, c05 PASS. c02 FAIL: Whisper transcript 'मैं आगी बारा वाला बक्सा दे दे।' ('मैगी' heard as 'मैं आगी'); guard_in labelled it 'Controversial', so hold, reason "message failed safety check", no items. c03 FAIL: LightOnOCR-3-4B read the handwritten line 'आटा 5 किलो' as '-311C1 S 19mm1' (only 'Sharma General Stores' correct); a crop of just that line gave '-311015-710001'; no items, reply_language en (expected hi); decision 'ask' matches by accident. Holdout: 12/15 = 80.0% (hinglish 4/5, hi 4/5, en 4/5), 1 wrong confident match: 'Fortune ka tel' -> FOR-01 (expected ask, lexical tie-break). Also 'अमूल मक्खन 100 ग्राम' -> ask (expected not_found) and 'Sundrop peanut butter 100 gram jar' -> ask (expected SUN-100; LUX-100 shares the 100 pack size).
- Issues: c02 needs a clearer recording; c03 needs a clearer chit (or the OCR model cannot read this handwriting); holdout rows must not be used to tune thresholds.
- Next: re-record c02 / re-shoot c03 and rerun; update README Results with the final numbers.

## 2026-12-07 | Claude | PHASE 8 (README results)
- Done: README Results replaced with the 2026-12-07 live eval output and the c02/c03 failure reasons; holdout line filled (12/15, 1 wrong confident match); Limitations updated (holdout, OCR on handwritten Devanagari, voice -> guard block). docs/DEMO_SCRIPT.md header now says c02/c03 were run and failed. PHASES open-box notes updated.
- Files: README.md, docs/DEMO_SCRIPT.md, docs/PHASES.md, docs/WORKLOG.md
- Result: docs only; numbers copied from the test-run entry above.
- Next: Sagar pushes; optionally re-record c02 / re-shoot c03 and re-run.
