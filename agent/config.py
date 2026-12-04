"""Model IDs and SIE settings in one place. Model IDs come from docs/SIE_NOTES.md."""
import os

from dotenv import load_dotenv
from sie_sdk import SIEClient

load_dotenv()

SPEECH_MODEL = os.environ.get("MUNEEMJI_SPEECH_MODEL", "openai/whisper-large-v3-turbo")
OCR_MODEL = os.environ.get("MUNEEMJI_OCR_MODEL", "lightonai/LightOnOCR-3-4B")
EXTRACT_MODEL = os.environ.get("MUNEEMJI_EXTRACT_MODEL", "Qwen/Qwen3.8-27B-FP8")

# Match thresholds on the reranker score scale (0..1; same-brand look-alikes saturate near 1).
# CALIBRATED 2026-12-04 with scripts/dev/calibrate_match.py on data/matching_queries.csv (31 rows, live SIE):
# 31/31 correct, 0 wrong confident matches; 330 of 750 grid combinations tied, the most cautious one was chosen.
TOP_MIN = 0.95  # reranker top-1 must reach this, else not_found
GAP_MIN = 0.2   # reranker top-1 minus top-2 (among pack-size survivors) needed to match without tie-breaks
LEX_GAP = 0.25  # lexical tie-break: winner's brand/product-word coverage must beat the runner-up by this much
COS_GAP = 9.0   # bge-m3 cosine tie-break margin; 9.0 = OFF (no calibration row needed it)

# The first OCR / extraction call can take minutes (cold start), so allow a long read timeout.
READ_TIMEOUT_S = float(os.environ.get("SIE_READ_TIMEOUT_S", "600"))


class MissingApiKey(RuntimeError):
    """SIE_API_KEY is not set."""


def make_client() -> SIEClient:
    """Build the SIE client from SIE_API_KEY and optional SIE_BASE_URL."""
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        raise MissingApiKey("SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    base_url = os.environ.get("SIE_BASE_URL") or None
    return SIEClient(base_url, api_key=api_key, read_timeout_s=READ_TIMEOUT_S)


def cache_enabled() -> bool:
    return os.environ.get("SIE_CACHE") == "1"
