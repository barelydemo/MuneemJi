# SIE notes (facts only, verified by running code)

Purpose: so no one guesses SIE details. Add only what you have actually seen work or fail.

## Setup
- Account and API key: console.superlinked.com. Key goes in .env, never in code.
- SDK: pip install sie-sdk
- Cookbook: Superlinked cookbook (follow its examples for exact calls)
- Environment variable names: TODO (check cookbook and copy exact names into .env.example)

## Capabilities tested
| Capability | Model name used | Works? | Quality notes | Date |
|---|---|---|---|---|
| Speech to text (Hindi) | openai/whisper-large-v3-turbo | Yes (tested on 1 sample only) | 1 clean Hindi sample; mp4 accepted directly; output in Devanagari with numbers as words; 7 of 7 key items correct | 2026-12-01 |
| OCR / handwritten photo | zai-org/GLM-OCR (script ready) | not tested | scratch/chit.jpg missing, so not run | 2026-12-01 |
| PDF to text | - | not tested | no script yet | |
| Structured extraction | urchade/gliner_multi-v2.1 (labels item, quantity, unit) | Call works; quality POOR | Mixed Devanagari+Hinglish order: only 2 entities found (quantity '5 kg' 0.819, item 'Parle-G biscuit' 0.861). Missed Maggi, 2 box, atta, oil, 3 packet. Not usable alone | 2026-12-01 |
| Embeddings | BAAI/bge-m3 (dense, is_query for query) | Yes | Query 'मैंगी बारावाला बॉक्स': top-1 MAG-12 'Maggi 12 wala box' 0.580, but look-alike MAG-04 close at 0.512. Cosine margin is small | 2026-12-01 |
| Reranking | Qwen/Qwen3-Reranker-0.6B (BAAI/bge-reranker-v2-m3 'not found' on Serverless) | Yes | Top-3: MAG-12 0.999, MAG-04 0.922, BIS-PAR 0.001. Correct winner, but look-alike also scores >0.85 | 2026-12-01 |
| Guard | Qwen/Qwen3Guard-Gen-4B via client.chat_completions | Yes | 3/3 correct: Hindi reply Safe, English reply Safe, threat 'Unsafe / Violent'. Output is text 'Safety: X' then 'Categories: Y' | 2026-12-01 |

## SDK facts (from the installed sie-sdk 0.11.4 and the docs pages, not from a live call)
- `from sie_sdk import SIEClient, Item, SIEError`; client: `SIEClient(api_key=...)`. Env vars per docs: `SIE_API_KEY`, `SIE_BASE_URL` (optional; without it the client uses SIE Serverless when a key is set).
- `client.extract(model, items, *, labels=None, output_schema=None, instruction=None)` returns ExtractResult with `entities` (text, label, score, start, end), `data`, `error`.
- `client.encode(model, items, *, output_types=None, is_query=None, ...)` returns EncodeResult with `dense` (numpy float32); a list input returns a list.
- `client.score(model, query, items)` returns ScoreResult with `scores`: list of {item_id, score, rank}, sorted best first (rank 0 = best).
- Audio input: `Item(audio={"data": bytes, "format": "mp4"})` (AudioInput also has an optional `sample_rate`).

## Limits, errors, gotchas
- sie-sdk >= 0.3.4 needs Python 3.12+ (install failed on 3.11).
- `client.list_models()` works with the Serverless key: 54 models on 2026-12-01. Check it before using a new model ID.
- BAAI/bge-reranker-v2-m3 is NOT on Serverless: RequestError "Model 'BAAI/bge-reranker-v2-m3' not found". Rerankers available: Qwen/Qwen3-Reranker-0.6B, Qwen/Qwen3-Reranker-4B, tencent/R3-rerank-0.6b, Qwen/Qwen3-VL-Reranker-2B.
- Other models seen in list_models: OCR zai-org/GLM-OCR, lightonai/LightOnOCR-2-1B, lightonai/LightOnOCR-3-4B, docling:ocr; guard Qwen/Qwen3Guard-Gen-4B, ibm-granite/granite-guardian-3.0-2b, fastino/gliguard-LLMGuardrails-300M.
- Whisper extract result is a dict in `result["data"]`: {'text': ..., 'language': None, 'duration_ms': ...}. The text starts with a leading space.
- Guard: `client.chat_completions("Qwen/Qwen3Guard-Gen-4B", [{"role": "user", "content": msg}], max_completion_tokens=64, temperature=0)["choices"][0]["message"]["content"]`. Screens harmful content only, not business rules.
- OCR (from superlinked.com/ocr, not yet run): `client.extract("zai-org/GLM-OCR", Item(images=[{"data": jpeg_bytes, "format": "jpeg"}]))`, text in `result["entities"][0]["text"]`.
- Match thresholds: the look-alike MAG-04 got reranker 0.922, above the proposed high threshold 0.85. Matching needs a margin check (top-1 minus top-2), not only an absolute threshold.
- Windows: printing Devanagari to the console fails with cp1252 UnicodeEncodeError; scripts call sys.stdout.reconfigure(encoding="utf-8").
