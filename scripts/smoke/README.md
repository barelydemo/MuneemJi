# SIE smoke tests (Phase 1)

Run these yourself from the repo root, with the venv active and `SIE_API_KEY` set in `.env`.

```powershell
.\.venv\Scripts\Activate.ps1

# 1. Speech to text (mp4, ogg or wav)
python scripts/smoke/voice.py scratch/hindi_order.mp4

# 2. Entity extraction (item, quantity, unit) on a mixed Devanagari + Hinglish order
python scripts/smoke/extract.py

# 3. Catalogue match: bge-m3 cosine ranking, then a reranker on the top 3
#    (default Qwen/Qwen3-Reranker-0.6B; bge-reranker-v2-m3 is not on Serverless)
python scripts/smoke/match.py
python scripts/smoke/match.py Qwen/Qwen3-Reranker-4B

# 4. OCR (first call can take minutes: cold start). Optional 2nd arg = model ID
python scripts/smoke/ocr.py scratch/chit.jpg
python scripts/smoke/ocr.py scratch/chit.jpg lightonai/LightOnOCR-2-1B

# 5. Guard: 3 built-in messages through Qwen/Qwen3Guard-Gen-4B
python scripts/smoke/guard.py
```

After each run, record the model name, whether it worked, and quality notes in docs/SIE_NOTES.md.
