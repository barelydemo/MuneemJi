# Munim

Munim is an AI order desk for Indian distributors. Shopkeepers send orders the way they always have: a Hinglish text, a Hindi voice note, a photo of a handwritten chit, or a PDF purchase order. Munim turns each one into a structured order, matches every item to the distributor's catalogue with a confidence score, and asks the buyer instead of guessing when an item is unclear. It applies stock, credit-limit, pending-invoice and payment-history rules, replies in the buyer's language, runs a guard check on every message before it is sent, and waits for a human to approve anything that commits money.

Superlinked has permission to republish this project as an example.

## Hackathon
Infer-a-Thon (Superlinked x GeekRoom), Track 1: Agentic Businesses in India.

## How it works
The pipeline lives in `agent/pipeline.py` and runs these steps in order:
1. **Ingest** (`agent/ingest.py`): voice, photo, PDF or text becomes plain text, and the input language (en, hi or hi-en) is guessed with a simple word-based rule.
2. **Guard (incoming)** (`agent/guard.py`): the incoming text is checked for harmful content; an unsafe message puts the case on hold.
3. **Extract** (`agent/extract.py`): an LLM on SIE turns the text into typed items (what the buyer wrote, quantity, unit) using a strict JSON schema.
4. **Customer** (`agent/customer.py`): the buyer is identified from the sender id, or from a customer id or shop name in the message.
5. **Match** (`agent/match.py`): each item is matched to a catalogue item_code with a confidence; if two items are plausible the result is "ambiguous" (ask), and if nothing is close it is "not_found".
6. **Decide** (`agent/decide.py`): plain-code rules from `data/rules.md` give accept, partial, hold, ask or out_of_stock, with a plain-language reason.
7. **Reply + guard** (`agent/reply.py`, `agent/guard.py`): a template reply is filled in the buyer's language, checked against business never-send rules in code, then checked by the guard model; if any check fails, no message is sent.
8. **Approval** (`agent/approval.py`): accept and partial orders wait as "pending" until a person approves or rejects them; only an approved order is written to the committed-orders file.

Every case produces a JSON record in the format of `docs/CONTRACT.md` plus the reply text.

## Where SIE is used
Model ids exactly as used in the code (`agent/config.py`, `agent/match.py`, `agent/guard.py`):

| Step | SIE model |
|---|---|
| Speech to text (Hindi voice notes) | `openai/whisper-large-v3-turbo` |
| OCR (handwritten chit photos) | `lightonai/LightOnOCR-3-4B` |
| Structured extraction (LLM with JSON schema) | `Qwen/Qwen3.8-27B-FP8` |
| Embeddings for catalogue matching | `BAAI/bge-m3` |
| Reranker for catalogue matching | `Qwen/Qwen3-Reranker-0.6B` |
| Guard on incoming and outgoing messages | `Qwen/Qwen3Guard-Gen-4B` |

Plain code (no model): PDF text extraction (pypdf text layer), the language guess, customer lookup, exact alias matching, the pack-size filter and lexical tie-break in matching, all business rules (stock, credit, invoices, payments), reply templates, the business never-send checks, and the approval state machine. No other LLM provider is used by the pipeline.

## Results
Eval (`python scripts/run_cases.py`, live SIE, 2026-12-07, all 5 inputs present), exactly as printed by `eval/evaluate.py`:
```
c01: PASS
c02: FAIL
  - decision: expected 'accept', got 'hold'
  - needs_approval: expected True, got False
  - items count: expected 1, got 0
c03: FAIL
  - reply_language: expected 'hi', got 'en'
  - items count: expected 1, got 0
c04: PASS
c05: PASS
========================================
Total: 3/5
Score: 60.0%
```
Why c02 and c03 fail (input reading, not the order logic):
- **c02 (Hindi voice note)**: Whisper transcribed "मैगी बारह वाला बॉक्स दो" as "मैं आगी बारा वाला बक्सा दे दे।" ("Maggi" heard as "मैं आगी"). The incoming guard labelled that text "Controversial" and, because it fails closed, the case went on hold with no reply. This is the intended safe behaviour on a bad transcript, but the order was lost.
- **c03 (handwritten chit photo)**: LightOnOCR-3-4B read the handwritten line "आटा 5 किलो" as "-311C1 S 19mm1" (only "Sharma General Stores" was read correctly; a crop of just that line gave "-311015-710001"). With no items, Munim asked the buyer to clarify, in English because the OCR text was in Latin letters. The decision "ask" matches the expected one only by accident.

Matching:
- **Tuning set** (`data/matching_queries.csv`, 31 queries): 31/31 correct, 0 wrong confident matches (`scripts/dev/calibrate_match.py`, live, 2026-12-04). The pack-size and lexical checks were designed while looking at these same 31 rows, and 9 of them are exact copies of catalogue aliases, so this is a tuning number, not general accuracy. Before those checks the same set gave 18/31 at 0 wrong confident matches.
- **Holdout** (`data/matching_holdout.csv`, 15 new queries written after tuning, none copies an alias; `scripts/dev/holdout_match.py`, live, 2026-12-07, config thresholds, no tuning): 12/15 = 80.0% (en 4/5, hi 4/5, hinglish 4/5), **1 wrong confident match**: "Fortune ka tel" was matched to FOR-01 (1 L) instead of asking 1 L or 5 L. The other two misses were cautious: "अमूल मक्खन 100 ग्राम" (not in catalogue) gave ask instead of not_found, and "Sundrop peanut butter 100 gram jar" gave ask instead of SUN-100.

Latency per step (live runs recorded in `docs/SIE_NOTES.md` and `docs/WORKLOG.md`):
- End to end: text order 8.3 s on the first case (includes embedding the catalogue once), about 3.3 s for the next text and PDF cases.
- Incoming guard about 1.0-1.8 s; extraction 1.1-1.8 s; matching 0.75 s per text case (about 4-5 s on the first case for the catalogue embedding); reply + guard about 0.45 s.
- Voice (8 s Hindi clip): 5.3-9.5 s. OCR of a chit photo: about 5.4 s warm, but about 140 s on a cold start.

## How to run
Backend, from the repo root, Python 3.12:
```
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```
Fill `SIE_API_KEY` in `.env`. `GROQ_API_KEY` is not needed: the pipeline, API and UI do not use it (only the old comparison script `scripts/smoke/extract_groq.py` reads it).

Run the demo cases and the eval:
```
python scripts/run_cases.py     # runs c01..c05, writes cases/actual/, then runs the eval
python eval/evaluate.py         # eval only, on the existing cases/actual/ files
python -m pytest                # offline tests (live SIE tests are skipped unless RUN_LIVE=1)
```

API:
```
uvicorn api.main:app --port 8000
```

Web UI (in `web/`, Node.js installed):
```
cd web
npm install
copy .env.example .env.local    # NEXT_PUBLIC_API_URL=http://localhost:8000 (a public URL, not a secret)
npm run dev                     # open http://localhost:3000
```
Never put `SIE_API_KEY` in `web/`. A photo or voice case can take up to about 2 minutes the first time (cold OCR).

## Demo cases
From `docs/DEMO_CASES.md`. All data is synthetic.

| Case | Format | Language | What it shows |
|---|---|---|---|
| c01 | Text, clean order | Hinglish (hi-en) | Accept; reply in Hindi; waits for approval |
| c02 | Voice note, "Maggi 12 wala box" | Hindi (hi) | Messy match to MAG-12 with confidence shown |
| c03 | Photo of handwritten chit, "Atta 5kg" (several brands exist) | Hindi (hi) | Ask which brand, do not guess |
| c04 | PDF purchase order, customer has 3 pending invoices | English (en) | Hold by rule, polite message |
| c05 | Text, 50 boxes requested, 30 in stock | Hinglish (hi-en) | Partial; says what ships and what does not |

## Limitations and assumptions
- Sender identity is assumed to come from the WhatsApp number. There is no WhatsApp integration; for the voice demo the sender is set in `cases/senders.json`.
- All data (catalogue, customers, orders) is synthetic. The voice notes and photos are the team's own.
- The matching rules and thresholds were calibrated on a small set (31 queries); on a 15-query holdout they scored 12/15 with one wrong confident match (see Results).
- OCR is not deterministic: the same photo can give different spellings on different runs. It could not read our handwritten Devanagari chit for c03 at all.
- Speech-to-text errors on a short voice note (c02) can make the incoming guard block a harmless order; the order is then held, not guessed.
- PDFs need a text layer. Scanned PDFs have no OCR fallback yet.
- Each reply uses one language (Hindi for Hindi and Hinglish input, English otherwise).
- Language detection is a simple word-based rule, not a model.
- The approval store is a local file (`.cache/approvals.json`) with no login and no locking: a single-user local demo.

## Closest existing products
The closest product we found is **Bizom**, an Indian retail-distribution platform. Its WhatsApp Ordering Bot lets retailers place B2B orders over WhatsApp 24/7 and is integrated with Bizom's SFA and DMS ([bizom.com/whatsapp-bot](https://bizom.com/whatsapp-bot/)).
In November 2026 Bizom announced a voice AI agent with SquadStack.ai. On phone calls it takes kirana orders in Hinglish, resolves aliases like "35 rupees wala", builds a structured cart and writes the order back into Bizom. WhatsApp voice-note ordering is listed as a planned addition ([CXOToday, 25 Nov 2026](https://cxotoday.com/media-coverage/bizom-partners-with-squadstack-ai-to-bring-voice-ai-ordering-to-indias-kirana-stores/)).
Munim takes orders in the form the shopkeeper already sends: a free-text message, a Hindi voice note, a photo of a handwritten chit, or a PDF purchase order. Before anything is committed, it checks stock, credit limit, pending invoices and payment history, guard-checks every reply, and waits for a person to approve the order.
Neither Bizom page mentions photo or PDF orders, credit or invoice checks, or a human approval step. Bizom is a production product; Munim is a hackathon prototype.

## License
MIT, see [LICENSE](LICENSE).
