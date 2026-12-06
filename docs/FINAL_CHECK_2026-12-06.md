# Final check, 2026-12-06 (read-only checks, by Claude)

No secret values were read or printed: only file path and line number. `.env`, `.env.local`, `web/.env.local`, `.venv`, `node_modules`, `.git` and `web/.next` were excluded from all searches.

## Runs
- `python scripts/run_cases.py` (live SIE, 14:44): c01 PASS, c02 FAIL (actual output file is missing), c03 FAIL (actual output file is missing), c04 PASS, c05 PASS. "Total: 3/5", "Score: 60.0%". c02 and c03 printed MISSING (no file cases/inputs/c02.*, c03.*).
- `scripts/dev/holdout_match.py`: NOT run, because data/matching_holdout.csv does not exist.
- `python -m pytest` (offline): "220 passed, 14 skipped, 1 warning".

## Checklist
| Check | Result | Evidence |
|---|---|---|
| requirements.txt vs imports (agent/, api/, scripts/, eval/) | PROBLEM, fixed | Third-party imports: sie_sdk, dotenv, pydantic, numpy, fastapi, pypdf, httpx. `httpx` was missing (imported by scripts/smoke/extract_groq.py, and needed by FastAPI's TestClient in tests/test_api.py). Added `httpx==0.29.0` (installed version). `superlinked` appears only inside a docstring URL in scripts/smoke/extract_llm.py, not a real import. `uvicorn` and `python-multipart` are not imported but are needed to run the API (already listed). |
| requirements.txt pinning | NOTE | The 9 existing lines are unpinned or loosely pinned (not changed; task allows adding missing lines only). Installed: sie-sdk 0.11.4, pydantic 2.14.4, python-dotenv 1.2.4, pytest 9.2.0, numpy 2.5.5, fastapi 0.165.0, uvicorn 0.55.0, python-multipart 0.0.34, pypdf 7.2.0. |
| .gitignore entries | OK (one note) | Present: `.env`, `.env.local`, `web/.env.local`, `.cache/`, `scratch/`, `.venv/`, `__pycache__/`, `web/.next/`, `web/node_modules/`. Note: node_modules is only ignored under web/ (no root node_modules exists). `.gitignore` has no newline at the end of the last line (harmless). |
| .env.example has no real values | OK | `SIE_API_KEY=` and `GROQ_API_KEY=` are empty. web/.env.example and web/.env.local.example contain only `NEXT_PUBLIC_API_URL=http://localhost:8000`. |
| Secret-like strings in repo | OK | Hits: docs/AUDIT_2026-12-04.md:41, docs/WORKLOG.md:102, :123, :208 (the word "sk-sie" in notes, 0 key characters after it); scripts/smoke/extract_groq.py:52 ("Bearer " followed by a variable, no literal key); tests/test_api.py:86 (fake test string "sk-sie-should-not-leak" used to prove errors do not leak). No `gsk_`, no value after `SIE_API_KEY=`/`GROQ_API_KEY=`. |
| web/ does not use server secrets | OK | Only `process.env.NEXT_PUBLIC_API_URL` in web/lib/api.ts:4 (a public URL). No SIE_API_KEY or GROQ_API_KEY in web/app, web/components, web/lib or the web example env files. web/.env.local exists (43 bytes, git-ignored); it was not read. Sagar should confirm it only holds NEXT_PUBLIC_API_URL (the 2026-12-01 audit once found an SIE key there). |
| Large or private files | OK | cases/inputs: c01.txt 111 B, c04.pdf 1157 B, c05.txt 81 B. scratch/: chit.png 1151419 B, hindi_order.mp4 134652 B, po.pdf 3000 B. Nothing over 10 MB in the repo (outside .venv, node_modules, .git, web/.next). scratch/ holds the team's own voice and photo and is git-ignored. |
| Files named in docs/CONTRACT.md exist | PROBLEM | Exist: data/catalogue.csv, data/customers.csv, data/rules.md, cases/expected/c01..c05.json, cases/inputs/c01.txt, cases/inputs/c04.pdf (and c05.txt). Missing: cases/inputs/c02 (voice, .ogg/.wav per CONTRACT) and cases/inputs/c03 (photo, .jpg per CONTRACT). |

## Other things noticed (not fixed: reporting only)
- CONTRACT.md example shows `"decision": "hold"` with `"needs_approval": true`, but rules.md and the code give needs_approval false for hold. The example is illustrative; Sagar and Shreya may want to align it.
- cases/expected/c03.json expects customer_id C001, but a chit photo usually has no shop name and cases/senders.json only has c02. If the OCR text does not name the shop, the pipeline cannot find the customer. The decision is still "ask", and the eval does not compare customer_id, so the score is not affected. Adding `"c03": "C001"` to cases/senders.json (Shreya's folder) would make the record match.
- The API also accepts .mp4 audio, but CONTRACT names .ogg/.wav for c02; the scratch voice note is .mp4.
- web/.env.local.example and web/.env.example both exist with the same line.
- docs/DEMO_CASES.md checkboxes and "Eval score: TODO" are still unfilled (Shreya's file, not changed).
