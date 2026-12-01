# MuneemJi: instructions for Claude Code

@AGENTS.md

(The rules in AGENTS.md apply fully. Everything below is additional.)

## What this project is
MuneemJi is an AI order-desk agent for Indian distributors, built for the Infer-a-Thon hackathon (Superlinked x GeekRoom, Track 1: Agentic Businesses in India). Submission deadline: 7 December. It reads messy WhatsApp-style orders (text, voice, photo, PDF) in at least two languages, matches items to a catalogue with a confidence score, checks stock, credit and payment history, replies in the buyer's language, and waits for a human to approve anything that commits money. It must use SIE (Superlinked Inference Engine).

## Start of every session (do this first, silently)
1. Read docs/PHASES.md and find the current phase.
2. Read docs/CONTRACT.md (CSV columns and JSON format).
3. Read the last 40 lines of docs/WORKLOG.md.
4. Read docs/SIE_NOTES.md before writing any code that calls SIE.
Then work ONLY on the current phase.

## End of every task (do this last)
Append one entry to docs/WORKLOG.md using the format at the top of that file. Never edit or delete old entries. Tick finished checkboxes in docs/PHASES.md. If you learned anything about how SIE works (model names, request format, limits, errors), add it to docs/SIE_NOTES.md.

## Ownership of folders
- agent/, tests/, app code, demo/: Sagar owns; you may edit these.
- data/, cases/: Shreya owns. Never edit, rename, or delete anything here unless I explicitly ask. You may read them.
- docs/CONTRACT.md: shared between Sagar and Shreya. Never change it without asking me first, because changes break Shreya's work.

## Product rules (these are hackathon requirements, never break them)
- Never guess an item match. If confidence is low or the item is ambiguous, the agent must ask the buyer.
- Every outgoing message must pass a guard check before it is sent.
- Anything that commits money must wait for human approval (needs_approval = true until a human approves).
- Every case produces a structured JSON record that follows docs/CONTRACT.md, plus the message text.
- Reply in the buyer's language.

## Honesty rules
- Never claim something works, or that tests pass, unless you actually ran it and saw the output. Paste the real result in WORKLOG.
- Never fake or hardcode results to make a demo look good. If a case is mocked, label it clearly as MOCK in code and in WORKLOG.
- If SIE (or any model) does something badly (for example poor Hindi transcription), say so plainly and record it in docs/SIE_NOTES.md. Do not hide it.
- Do not invent SIE function names, model names, or endpoints. Check the installed sie-sdk package, the Superlinked cookbook, or docs/SIE_NOTES.md. If you cannot verify, stop and ask me.

## Code style
- Python 3.12, type hints, Pydantic models for all structured data, small single-purpose functions.
- Code and comments in English. Talk to me in simple Hinglish (Roman script), short and clear.
- Keep it simple. No LangChain, no heavy frameworks, no vector database (use in-memory numpy). No new dependency without asking me.
- Every module gets at least one pytest test using the sample cases.
