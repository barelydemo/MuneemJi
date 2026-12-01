# Design

## One-line summary
An order arrives in any format, the agent turns it into structured data, matches items to the catalogue, applies business rules, replies in the buyer's language, and a human approves anything that commits money.

## Pipeline
1. ingest: voice, photo, PDF, text become plain text (SIE speech, OCR/document models).
2. extract: plain text becomes typed fields (SIE structured extraction).
3. match: raw item text to catalogue item_code, with confidence (SIE embeddings, then reranker).
4. decide: apply rules using stock, credit limit, pending invoices, payment history.
5. reply: write the message in the buyer's language (LLM and/or SIE translation).
6. guard: check the message before sending (SIE guard).
7. approval: if money is committed, wait for human approval.
8. output: message + JSON record following docs/CONTRACT.md.

## Modules (all in agent/)
- schema.py: Pydantic models, the single source of truth for the JSON format
- ingest.py, extract.py, match.py, decide.py, reply.py: one per pipeline step
- A pipeline runner and app/UI come later (Phase 6 and 7)

## API (api/main.py, FastAPI, port 8000)
CORS allows http://localhost:3000 (the Next.js UI in web/).
- GET /health: returns {"status": "ok"}
- POST /process: multipart form with customer_id (required), file (optional), text (optional). Returns 501 for now; will return an agent.schema.CaseResult.
- POST /approve/{case_id}: human approval of a case. Returns 501 for now.
- GET /cases: list of processed cases. Returns [] for now.

## Match outcomes
- matched: confidence at or above the high threshold, safe to use
- ambiguous: more than one plausible item, or confidence in the middle band, the agent asks the buyer
- not_found: nothing close enough, the agent says so and never picks one
Initial thresholds (PROPOSED, to be tuned on Shreya's data in Phase 3): high = 0.85, low = 0.50. Record the final numbers here.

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
