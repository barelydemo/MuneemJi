# Smoke tests (Phase 1)

Run from the repo root with the venv python. Keys come from `.env` (`SIE_API_KEY`, and `GROQ_API_KEY` for the Groq script).

```powershell
# 1. Speech to text, SIE openai/whisper-large-v3-turbo (mp4, ogg or wav)
.\.venv\Scripts\python.exe scripts/smoke/voice.py scratch/hindi_order.mp4

# 2. Entity extraction, SIE urchade/gliner_multi-v2.1 (NOT suitable for orders; kept for the record)
.\.venv\Scripts\python.exe scripts/smoke/extract.py

# 3. LLM order extraction, SIE json_schema output. Default model Qwen/Qwen3.8-27B-FP8.
#    Optional: model ID, then a text file to extract instead of the built-in inputs a-c.
.\.venv\Scripts\python.exe scripts/smoke/extract_llm.py
.\.venv\Scripts\python.exe scripts/smoke/extract_llm.py Qwen/Qwen3.8-27B-FP8 path\to\order.txt

# 4. Same extraction on Groq, for comparison only (external, not SIE). Default openai/gpt-oss-20b.
.\.venv\Scripts\python.exe scripts/smoke/extract_groq.py

# 5. Catalogue match: SIE BAAI/bge-m3 cosine, then a reranker on the top 3
#    (default Qwen/Qwen3-Reranker-0.6B; optional reranker model ID)
.\.venv\Scripts\python.exe scripts/smoke/match.py
.\.venv\Scripts\python.exe scripts/smoke/match.py Qwen/Qwen3-Reranker-4B

# 6. OCR of a chit photo (.jpg or .png). Use LightOnOCR-3-4B (best on handwritten Hindi).
#    Default model zai-org/GLM-OCR; the first call can take minutes (cold start).
.\.venv\Scripts\python.exe scripts/smoke/ocr.py scratch/chit.png lightonai/LightOnOCR-3-4B

# 7. PDF text layer with pypdf (local, no network). This is the working PDF path.
.\.venv\Scripts\python.exe scripts/smoke/pdf_text.py scratch/po.pdf

# 8. PDF via SIE docling (FAILED with all_items_failed on Serverless; kept for the record)
.\.venv\Scripts\python.exe scripts/smoke/pdf.py scratch/po.pdf

# 9. Guard: 3 built-in messages through SIE Qwen/Qwen3Guard-Gen-4B
.\.venv\Scripts\python.exe scripts/smoke/guard.py
```

Results are recorded in docs/SIE_NOTES.md and docs/WORKLOG.md.
