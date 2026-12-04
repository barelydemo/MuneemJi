# Contract (shared between Sagar and Shreya)

Version: 1
Rule: this file changes only when both agree. Bump the version number when it changes and add a line to docs/WORKLOG.md.

## data/catalogue.csv
Columns, in this order:
item_code, name_en, name_hi, aliases, price, stock
- aliases: several names separated by a pipe character, for example: Maggi 12 wala box|Maggi masala box|maggi 12 pack
- price and stock are numbers.

## data/customers.csv
Columns, in this order:
customer_id, name, credit_limit, outstanding, pending_invoices, last_payments
- pending_invoices is a number (count of unpaid invoices).
- last_payments is exactly "late N/M": N late payments out of the last M payments, M is 3 or 4. Example: "late 2/4". "late 0/3" means all of the last 3 were on time.

## data/rules.md
Plain-language business rules written by Shreya (credit, stock, approval). Claude implements these in decide.py.

## Case files
- cases/inputs/ holds one input per case, named c01.txt, c02.ogg or .wav, c03.jpg, c04.pdf, and so on.
- cases/expected/ holds one expected JSON per case, named c01.json, c02.json, and so on.

## Output JSON (one per case)
Core fields (required):
- case_id: string
- items: list of objects, each with item_code (string or null), qty (number), match_confidence (number 0 to 1)
- decision: one of "accept", "partial", "hold", "ask", "out_of_stock"
- reason: string, plain language
- reply_language: one of "en", "hi", "hi-en"
- reply_language mapping: reply_language = "hi" when input_language is "hi" or "hi-en"; "en" when input_language is "en".
- needs_approval: true or false

Extra fields (optional, additive):
- customer_id: string
- input_format: "text", "voice", "photo", "pdf"
- input_language: one of "en" (English), "hi" (Hindi in Devanagari), "hi-en" (Hinglish: Hindi in Roman script, often mixed with English). No other values.
- items[].raw_text: what the buyer actually wrote or said
- items[].match_status: "matched", "ambiguous", "not_found"
- reply_message: the text sent to the buyer
- guard_passed: true or false

Example:
{
  "case_id": "c04",
  "customer_id": "C002",
  "input_format": "pdf",
  "items": [
    {"raw_text": "Maggi 12 wala box", "item_code": "MAG-12", "qty": 2, "match_confidence": 0.91, "match_status": "matched"}
  ],
  "decision": "hold",
  "reason": "3 invoices pending, credit limit exceeded",
  "reply_language": "en",
  "needs_approval": true,
  "guard_passed": true
}

## How the eval script compares
For each case it compares expected vs actual on: decision, each item's item_code and qty, needs_approval, reply_language. It prints per-case pass or fail and an overall score. Free text (reason, reply_message) is not compared exactly.
