# Demo script (about 3 minutes)

Behaviour below for c01, c04 and c05 is copied from the live run of `python scripts/run_cases.py` on 2026-12-06 (eval 3/5). **c02 and c03 were run live on 2026-12-07 and both FAILED**: Whisper heard c02 as 'मैं आगी बारा वाला बक्सा दे दे।' (guard 'Controversial', case held), and the OCR read the c03 chit as '-311C1 S 19mm1' (no items, English ask). Their lines below show the EXPECTED behaviour from `cases/expected/`, not what happens today. Re-record c02 / re-shoot c03 and re-run, or skip them in the live demo and show the failure honestly.

## Before the demo
- Start the API: `uvicorn api.main:app --port 8000`. Start the UI: `cd web` then `npm run dev`, and open http://localhost:3000.
- **Warm-up:** run the photo case (c03) once before the demo. The first OCR call can take about 140 s (cold start); warm, it takes about 5 s. Run c02 (voice) once too.
- Keep `cases/actual/` and `cases/expected/` open in an editor as the fallback.

## Intro (30 s)
"Indian distributors get orders on WhatsApp as Hinglish texts, Hindi voice notes, photos of handwritten chits and PDFs, and staff retype every one by hand. Munim is an AI order desk that reads all of these, matches each item to the catalogue with a confidence score, checks stock, credit and payment history, and replies in the buyer's language. All the models (speech, OCR, extraction, embeddings, reranking and the safety guard) run on Superlinked's SIE. And nothing that commits money happens until a person approves it."

## c01: text, Hinglish, accept (25 s)
- **Show:** click c01. Input: "Namaste bhaiya, 2 box Maggi 12 wala aur 3 Coke chhota bottle bhej dena aaj. - Sharma General Stores".
- **Munim does:** customer C001 found from the shop name; MAG-12 x2 and COL-250 x3 matched; decision **accept**; reason "All 2 item(s) in stock; order value 348 is within C001's available credit; no pending-invoice or payment-history hold."; input hi-en, so the reply is in Hindi: "आपका ऑर्डर मिल गया है। इसकी जानकारी जाँच के लिए भेज दी गई है। पुष्टि होने पर हम आपको बताएँगे।"; guard passed; approval **pending**. Click **Approve** and show the committed order line.
- **Say:** "A clean Hinglish order is matched, checked and answered in Hindi, but it is committed only when I press Approve."

## c02: voice note, Hindi (MESSY MATCH) (30 s)
- **Show:** click c02 (Hindi voice note: "Maggi barah wala box do").
- **Munim does (expected, not yet run):** Whisper transcribes it; the item "मैगी बारह वाला बॉक्स" is matched to **MAG-12** (Maggi 12-pack box) and not to the 4-pack look-alike, because the pack-size number 12 filters the reranker's candidates; decision **accept**, reply in Hindi, approval pending. The sender comes from the WhatsApp number (`cases/senders.json`, C001).
- **Say:** "The reranker alone thinks the 4-pack and the 12-pack are the same; Munim reads the '12' in a spoken Hindi order and picks the right box, with its confidence shown."

## c03: photo of a handwritten chit (THE ASK) (30 s)
- **Show:** click c03 (photo of a chit: "आटा 5 किलो").
- **Munim does (expected, not yet run):** LightOnOCR reads the chit; "आटा 5 किलो" fits more than one 5 kg atta brand, so the match is **ambiguous**; decision **ask**, no item is guessed, the reply asks the buyer which brand; nothing to approve.
- **Say:** "When two brands fit, Munim asks the buyer instead of guessing."

## c04: PDF purchase order (THE RULE HOLD) (25 s)
- **Show:** click c04 (PDF PO from C002: Parle-G 100g x10, Tata Salt 1kg x5).
- **Munim does:** PAR-100 x10 and TAT-01 x5 matched exactly; decision **hold**; reason "On hold for review: C002 has 3 pending invoices (hold at 3 or more); C002 was late on 2 of the last 4 payments (hold at 2 or more)."; English reply: "Your order is currently on hold because your account requires a payment/invoice review. Please contact our team for assistance. The order has not been confirmed."; approval not required, the UI shows "Needs a human to follow up".
- **Say:** "Stock is fine, but the business rules hold this order, and the reply never promises anything."

## c05: text, Hinglish (THE PARTIAL) (20 s)
- **Show:** click c05. Input: "Bhaiya Maggi 12 pack wala 50 box chahiye, jaldi bhej do."
- **Munim does:** MAG-12 x50 matched; decision **partial**; reason "Partial stock: MAG-12: 50 requested, 30 in stock, 20 unavailable."; Hindi reply: "आपने 50 मैगी नूडल्स 12 पैक बॉक्स माँगा है। अभी 30 उपलब्ध है। बाकी 20 फिलहाल उपलब्ध नहीं है। ..."; approval pending.
- **Say:** "Only 30 of 50 are in stock, so Munim says exactly what can ship and still waits for a human."

## Close (20 s)
"Five orders in four formats and two languages, each turned into a structured JSON record: speech, OCR, extraction, matching and the guard all run on Superlinked SIE, and the business rules and approval stay in plain, auditable code. Munim asks when unsure, holds when the rules say so, and never commits money without a person."

## If something fails live
- Open the case's JSON in `cases/actual/` (c01, c04, c05 exist from the 2026-12-06 run) next to `cases/expected/`, and run `python eval/evaluate.py` to show the score.
- If the API is down, the UI shows a red "Cannot reach the API" box: restart `uvicorn api.main:app --port 8000`.
- If OCR is slow (cold start), say so and move on to c04, then come back.
