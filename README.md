# MuneemJi

**Workflow:** A distributor's order desk. Today, staff listen to voice notes, squint at handwritten chits and PDFs, check stock and credit by memory or registers, and retype every order by hand.
**Input:** Messy WhatsApp-style orders: Hinglish and English text, Hindi voice notes, photos of handwritten chits, and PDF purchase orders.
**Action:** The agent extracts structured order fields, matches items to the catalogue with a confidence score (and asks instead of guessing), applies stock, credit and payment-history rules, replies in the buyer's language after a guard check, and produces a JSON record. Anything that commits money waits for human approval.
**Proof:** Five demo cases across three input formats and two languages, each compared against hand-written expected JSON by an eval script that reports a score. See docs/DEMO_CASES.md.

## What already exists (to fill in before submission)
- Closest product anywhere in the world: TODO (research task)
- What MuneemJi handles that it does not: TODO

## How to run
TODO (fill in once the pipeline works)

## Project docs
- docs/PHASES.md: plan and progress
- docs/DESIGN.md: how it works
- docs/CONTRACT.md: data formats shared by the team
- docs/DEMO_CASES.md: the five demo cases
- docs/SIE_NOTES.md: what we learned about SIE
- docs/WORKLOG.md: what has been done, newest last
