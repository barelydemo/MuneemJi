# Demo cases

Hackathon rule: 5 cases, 3 input formats, 2 languages. Include 1 messy match, 1 case where the agent asks, 1 case held back by a rule. Shreya builds the inputs and expected JSON. Everything here is synthetic data.

| # | Input | Language | What the agent must do | Input ready | Expected JSON ready | Passing |
|---|---|---|---|---|---|---|
| c01 | Text, clean order | Hinglish (hi-en) | ACCEPT, send to approval | [ ] | [ ] | [ ] |
| c02 | Voice note, "Maggi 12 wala box" | Hindi (hi) | Messy match to MAG-12 with confidence shown | [ ] | [ ] | [ ] |
| c03 | Photo of handwritten chit, "Atta 5kg" (several brands exist) | Hindi (hi) | ASK which brand, do not guess | [ ] | [ ] | [ ] |
| c04 | PDF purchase order, customer has 3 invoices pending | English (en) | HOLD by rule, polite message | [ ] | [ ] | [ ] |
| c05 | Text, 50 boxes requested, 30 in stock | Hinglish (hi-en) | PARTIAL, state what ships and what does not | [ ] | [ ] | [ ] |

## Demo must show (from the hackathon brief)
- [ ] Five cases across three input formats and two languages
- [ ] One messy reference matched correctly
- [ ] One unclear case where the agent asks instead of guessing
- [ ] One case held back because of a rule
- [ ] The final output and messages

## Measured result
Eval score: TODO (fill after Phase 6)
