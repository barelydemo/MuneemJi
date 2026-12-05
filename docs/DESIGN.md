# Design

## One-line summary
An order arrives in any format, the agent turns it into structured data, matches items to the catalogue, applies business rules, replies in the buyer's language, and a human approves anything that commits money.

## Pipeline
1. ingest: voice, photo, PDF, text become plain text (SIE speech, OCR/document models).
   PDF = text layer first (pypdf); OCR fallback for scanned PDFs later, only if time.
2. extract: plain text becomes typed fields (SIE structured extraction).
3. match: raw item text to catalogue item_code, with confidence (SIE embeddings, then reranker).
4. decide: apply rules using stock, credit limit, pending invoices, payment history.
5. reply: write the message in the buyer's language (LLM and/or SIE translation).
6. guard: check the message before sending (SIE guard).
7. approval: if money is committed, wait for human approval.
8. output: message + JSON record following docs/CONTRACT.md.

## Model roles
- SIE: voice (openai/whisper-large-v3-turbo), OCR (lightonai/LightOnOCR-3-4B), extraction (Qwen/Qwen3.8-27B-FP8), matching (BAAI/bge-m3 + Qwen/Qwen3-Reranker-0.6B), guard (Qwen/Qwen3Guard-Gen-4B).
- Groq LLM: reply writing and decision explanation; extraction fallback only. Exact Groq model for these roles: TODO (only openai/gpt-oss-20b has been tested so far, for extraction comparison: 6/8).
- PDF text layer: pypdf (local library, not a model).

## Modules (all in agent/)
- schema.py: Pydantic models, the single source of truth for the JSON format
- ingest.py, extract.py, match.py, decide.py, reply.py: one per pipeline step
- A pipeline runner and app/UI come later (Phase 6 and 7)

## API (api/main.py, FastAPI, port 8000)
CORS allows http://localhost:3000 only (the Next.js UI in web/). Errors are JSON {"error": "..."} (no stack traces). No auth (local demo). Endpoints are sync and have no timeout: a cold OCR call can take ~140 s.
- GET /health: {"status": "ok"}
- GET /customers: [{customer_id, name}] only (no credit or payment data), for the UI's customer select.
- POST /process: multipart; exactly one of file (txt, pdf, png/jpg/jpeg, mp4/ogg/wav; max 20 MB) or text (saved as order.txt); optional customer_id (the sender; must exist in data/customers.csv). Saves the upload under .cache/uploads/<id>/, case_id = live-<8 hex>, runs agent.pipeline.process_case, saves .cache/results/<case_id>.json, registers the approval. Returns the CONTRACT result + approval_status + items[].name.
- POST /demo/{case_id}: c01..c05 from cases/inputs/ (sender from cases/senders.json); same response; 404 if the input is missing.
- GET /cases: [{case_id, decision, customer_id, approval_status}] from cases/actual/*.json and .cache/results/*.json (an API result wins over the run_cases.py file).
- GET /cases/{case_id}: full result + approval_status; 404 if unknown.
- POST /approve/{case_id} (JSON body {"approver": "sagar"} optional): pending -> approved, commits once to .cache/committed_orders.jsonl; returns {case_id, status, committed_order}. 409 with the reason if the state machine refuses (already approved/rejected, or hold/ask/out_of_stock); 404 if not registered.
- POST /reject/{case_id} (JSON body {"approver", "note"} optional): pending -> rejected; 409 / 404 as above.

## Match outcomes
- matched: confidence at or above the high threshold, safe to use
- ambiguous: more than one plausible item, or confidence in the middle band, the agent asks the buyer
- not_found: nothing close enough, the agent says so and never picks one
Match rule: an item is "matched" only if BOTH (1) the top-1 score is at or above the high threshold AND (2) the gap between the top-1 and top-2 scores is at least the minimum gap. If either fails, the item is "ambiguous" and the agent asks the buyer. Below the low threshold it is "not_found".
Why the gap rule: in the Phase 1 smoke test the look-alike "Maggi 4 pack" scored 0.922 on the reranker for the query "मैंगी बारावाला बॉक्स" (correct item 0.999), so an absolute threshold alone would let a look-alike pass.
Initial thresholds (PROPOSED, not final): high = 0.85, low = 0.50, minimum gap = TBD. Both the high threshold and the minimum gap are to be calibrated on Shreya's labelled queries in Phase 3. Record the final numbers here.

## Decision logic (rules come from data/rules.md written by Shreya)
1. If the customer is over the credit limit or has too many pending invoices: HOLD.
2. Else if stock is enough for every item: ACCEPT.
3. Else if some stock exists: PARTIAL.
4. Else: OUT_OF_STOCK, tell the buyer.
Exact numbers (for example how many pending invoices) live in data/rules.md. Do not hardcode them in two places.

## Safety
- No guessing on matches.
- Guard check before every outgoing message.
- Human approval before anything that commits money.
- Everything is logged in the JSON record.

## Hackathon requirement map
| Requirement | Where it is met |
|---|---|
| Uses SIE | ingest, extract, match, guard |
| 3+ input formats, 2+ languages | text, voice, photo, PDF; Hindi/Hinglish and English |
| Structured typed fields | extract.py, schema.py |
| Match with confidence, say so if no match | match.py |
| Decision with explanation | decide.py |
| Reply in buyer's language, guard, approval | reply.py, guard step, approval step |
| JSON output plus messages | pipeline output |
| Demo: 5 cases, 1 messy match, 1 ask, 1 hold | docs/DEMO_CASES.md |
| Name closest existing product | README.md |

## Non-goals
Real WhatsApp integration, payments, multi-tenant accounts. Mock APIs and synthetic data are fine.
