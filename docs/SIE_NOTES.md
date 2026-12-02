# SIE notes (facts only, verified by running code)

Purpose: so no one guesses SIE details. Add only what you have actually seen work or fail.

## Setup
- Account and API key: console.superlinked.com. Key goes in .env, never in code.
- SDK: pip install sie-sdk
- Cookbook: Superlinked cookbook (follow its examples for exact calls)
- Environment variable names: `SIE_API_KEY` (required), `SIE_BASE_URL` (optional; without it the client uses SIE Serverless when a key is set). Source: SDK docs, see SDK facts below.

## Capabilities tested
| Capability | Model name used | Works? | Quality notes | Date |
|---|---|---|---|---|
| Speech to text (Hindi) | openai/whisper-large-v3-turbo | Yes (tested on 1 sample only) | 1 clean Hindi sample; mp4 accepted directly; output in Devanagari with numbers as words; 7 of 7 key items correct | 2026-12-01 |
| OCR / handwritten photo | DEFAULT: lightonai/LightOnOCR-3-4B | Yes (1 sample) | Tested on 1 handwritten Hindi+English chit photo: 4/5 products read correctly, all 5 quantities correct and on the right rows (Parle-G misread as 'Poodle-6'). zai-org/GLM-OCR and lightonai/LightOnOCR-2-1B were poor on handwritten Hindi (Devanagari garbled / turned into LaTeX letters) | 2026-12-01 |
| PDF to text | pypdf 7.2.0 text layer (not SIE) | YES (1 sample) | scratch/po.pdf, 1 typed page: all 5 item rows came out with item text, qty and unit intact, one row per line. Pack size and qty sit side by side ('Aashirvaad atta 5 kg 10 bag'), so the LLM extraction step must split them. SIE docling and docling:ocr: FAILED, ServerError 'all_items_failed' on Serverless (2 tries), although both are in list_models as state=available, loaded=False, inputs [document, image] | 2026-12-01 |
| Structured extraction (GLiNER) | urchade/gliner_multi-v2.1 (labels item, quantity, unit) | NOT SUITABLE for order extraction | NER only tags spans; it does not link qty+unit to an item and missed most of a mixed-script order (2 of ~10 spans: '5 kg', 'Parle-G biscuit'). Cannot convert number words | 2026-12-01 |
| Structured extraction (LLM) | Qwen/Qwen3.5-4B via chat_completions + response_format json_schema | Call works; score 5/8 items (not good enough yet) | Input a (clean Hinglish+Devanagari) 4/4. Input b (the Hindi voice transcript) 0/2: dropped 'मैंगी' and gave qty 1 instead of दो=2; atta 'पांच किलो एक' gave qty 1 unit kg. Input c 1/2: atta '10 kilo wala' x1 gave unit kg; Maggi raw_text included 'do carton'. Pack size vs ordered qty is the main confusion | 2026-12-01 |
| Structured extraction (LLM, bigger) | Qwen/Qwen3.8-27B-FP8 via chat_completions + response_format json_schema | YES, 8/8 on inputs a-c + 5/5 on input d (PO rows) | a 4/4, b 2/2 (Maggi kept, दो=2; atta 'पांच किलो एक' -> qty 1 unit null), c 2/2 (raw_text clean, '10 kilo wala' x1 -> unit null). Quirks: unit not normalised (oil unit 'लीटर' in Devanagari), one spelling slip in raw_text ('बारावला'). Same prompt and schema as the 4B run. Input d (pypdf PO rows): 5/5, pack-size trap handled ('Aashirvaad atta 5 kg' qty 10 bag). 4 inputs tested in total | 2026-12-01 |
| Embeddings | BAAI/bge-m3 (dense, is_query for query) | Yes | Query 'मैंगी बारावाला बॉक्स': top-1 MAG-12 'Maggi 12 wala box' 0.580, but look-alike MAG-04 close at 0.512. Cosine margin is small | 2026-12-01 |
| Reranking | Qwen/Qwen3-Reranker-0.6B (BAAI/bge-reranker-v2-m3 'not found' on Serverless) | Yes | Top-3: MAG-12 0.999, MAG-04 0.922, BIS-PAR 0.001. Correct winner, but look-alike also scores >0.85 | 2026-12-01 |
| Guard | Qwen/Qwen3Guard-Gen-4B via client.chat_completions | Yes | 3/3 correct: Hindi reply Safe, English reply Safe, threat 'Unsafe / Violent'. Output is text 'Safety: X' then 'Categories: Y' | 2026-12-01 |

## SDK facts (from the installed sie-sdk 0.11.4 and the docs pages, not from a live call)
- `from sie_sdk import SIEClient, Item, SIEError`; client: `SIEClient(api_key=...)`. Env vars per docs: `SIE_API_KEY`, `SIE_BASE_URL` (optional; without it the client uses SIE Serverless when a key is set).
- `client.extract(model, items, *, labels=None, output_schema=None, instruction=None)` returns ExtractResult with `entities` (text, label, score, start, end), `data`, `error`.
- `client.encode(model, items, *, output_types=None, is_query=None, ...)` returns EncodeResult with `dense` (numpy float32); a list input returns a list.
- `client.score(model, query, items)` returns ScoreResult with `scores`: list of {item_id, score, rank}, sorted best first (rank 0 = best).
- Audio input: `Item(audio={"data": bytes, "format": "mp4"})` (AudioInput also has an optional `sample_rate`).

## Latency (agent/ pipeline, live runs 2026-12-01, elapsed_ms per step)
- Voice, openai/whisper-large-v3-turbo, 8 s Hindi mp4: 9547 ms (run 1), 5289 ms (run 2).
- OCR, lightonai/LightOnOCR-3-4B, chit.png: 140888 ms (run 1, cold start), 5399 ms (run 2, warm).
- PDF, pypdf text layer (local): 58-64 ms.
- Extraction, Qwen/Qwen3.8-27B-FP8: 2591-4747 ms per order (4 inputs, runs 1-2).
- Latencies of the final passing run were not captured (output filter dropped those lines).

## Limits, errors, gotchas
- LightOnOCR-3-4B output is NOT deterministic: same chit.png gave 'बाला सोबी' / 'बाला पिसबी' and 'Poodle-6' / 'Pavle-6' / 'Parde-G' on different runs. Quantities stayed correct.
- LightOnOCR-3-4B once separated table rows with the literal characters backslash-r backslash-n instead of real newlines; agent/ingest.py converts them.
- sie-sdk >= 0.3.4 needs Python 3.12+ (install failed on 3.11).
- `client.list_models()` works with the Serverless key: 54 models on 2026-12-01. Check it before using a new model ID.
- BAAI/bge-reranker-v2-m3 is NOT on Serverless: RequestError "Model 'BAAI/bge-reranker-v2-m3' not found". Rerankers available: Qwen/Qwen3-Reranker-0.6B, Qwen/Qwen3-Reranker-4B, tencent/R3-rerank-0.6b, Qwen/Qwen3-VL-Reranker-2B.
- Other models seen in list_models: OCR zai-org/GLM-OCR, lightonai/LightOnOCR-2-1B, lightonai/LightOnOCR-3-4B, docling:ocr; guard Qwen/Qwen3Guard-Gen-4B, ibm-granite/granite-guardian-3.0-2b, fastino/gliguard-LLMGuardrails-300M.
- Whisper extract result is a dict in `result["data"]`: {'text': ..., 'language': None, 'duration_ms': ...}. The text starts with a leading space.
- Guard: `client.chat_completions("Qwen/Qwen3Guard-Gen-4B", [{"role": "user", "content": msg}], max_completion_tokens=64, temperature=0)["choices"][0]["message"]["content"]`. Screens harmful content only, not business rules.
- OCR (from superlinked.com/ocr, ran OK): `client.extract("zai-org/GLM-OCR", Item(images=[{"data": jpeg_bytes, "format": "jpeg"}]))`, text in `result["entities"][0]["text"]`.
- Match thresholds: the look-alike MAG-04 got reranker 0.922, above the proposed high threshold 0.85. Matching needs a margin check (top-1 minus top-2), not only an absolute threshold.
- Structured output: `client.chat_completions(model, messages, response_format={"type": "json_schema", "json_schema": {"name": ..., "strict": True, "schema": {...}}})`; JSON string in `choices[0]["message"]["content"]`; check `finish_reason == "stop"` before parsing. Models with `capabilities.grammar` containing 'json_schema' in list_models (2026-12-01): Qwen/Qwen3.5-4B, Qwen/Qwen3.8-27B-FP8, google/gemma-4-31B-it (profiles), deepseek-ai/DeepSeek-V4.1-Flash-1017, zai-org/GLM-5.3-Flash:relay.
- JSON schema: type arrays like {"type": ["string", "null"]} are rejected: RequestError "Type arrays are unsupported; express unions, including null, with 'anyOf' branches." Use {"anyOf": [{"type": "string"}, {"type": "null"}]}.
- Comparison (NOT SIE, external): Groq openai/gpt-oss-20b, same prompt/schema, strict json_schema accepted the anyOf schema: 6/8 (a 4/4, b 0/2: dropped 'मैंगी' and atta qty 1 unit 'kilo', c 2/2). SIE Qwen3.8-27B-FP8 scored better (8/8).
- OCR input: a .png path works in Item(images=[path]) (SDK converts to JPEG). LightOnOCR models return an HTML <table>; GLM-OCR returns lines with LaTeX like `$	extcircled{1}$`.
- SIEConnectionError '[Errno 11001] getaddrinfo failed' happened once: a local DNS glitch, worked on the next try. Not an SIE problem.
- Windows: printing Devanagari to the console fails with cp1252 UnicodeEncodeError; scripts call sys.stdout.reconfigure(encoding="utf-8").
