"""Step 1: turn voice, photo, PDF, or text into plain text. Uses SIE for voice and photo, pypdf for PDF."""
import re
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from pypdf import PdfReader
from sie_sdk import Item, SIEClient

from agent.config import OCR_MODEL, SPEECH_MODEL, make_client
from agent.sie_utils import cached_text, with_retry

InputFormat = Literal["text", "voice", "photo", "pdf"]

FORMAT_BY_SUFFIX: dict[str, InputFormat] = {
    ".txt": "text",
    ".mp4": "voice",
    ".ogg": "voice",
    ".wav": "voice",
    ".png": "photo",
    ".jpg": "photo",
    ".jpeg": "photo",
    ".pdf": "pdf",
}
MIN_PDF_TEXT_CHARS = 20
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
DEVANAGARI_WORD = re.compile(r"[ऀ-ॿ]+")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")  # 2+ letters: ignores the 'G' in 'Parle-G'
HI_MAX_LATIN_SHARE = 0.2  # mostly Devanagari -> "hi"; more Latin words than this -> "hi-en"
# Romanised Hindi words that are not common English words ('do', 'to', 'me', 'is', 'are', 'so', 'the', 'no',
# 'in' are deliberately excluded).
HINGLISH_MARKERS = {
    "bhaiya", "bhai", "bhejo", "bhej", "bhejna", "bhejiye", "chahiye", "wala", "wali", "wale", "kijiye", "karo",
    "dijiye", "dena", "hai", "hain", "namaste", "dhanyavaad", "dhanyawad", "shukriya", "kal", "aaj", "abhi",
    "jaldi", "mujhe", "hum", "aap", "ka", "ki", "ke", "ko", "aur", "baki", "baaki", "nahi", "nahin", "kripya",
}
STRONG_HINGLISH_MARKERS = {"bhaiya", "bhai", "namaste", "chahiye", "wala", "wali", "wale"}  # 1 is enough


class IngestResult(BaseModel):
    text: str
    input_format: InputFormat
    source_path: str
    model: str | None  # None when no model was used (text file, pypdf)
    elapsed_ms: int


class UnsupportedInput(ValueError):
    """File type is not one of the supported input formats."""


class NeedsOcrFallback(RuntimeError):
    """The PDF has no usable text layer (probably a scan). OCR fallback is a stretch goal, not implemented."""


def detect_format(path: Path) -> InputFormat:
    try:
        return FORMAT_BY_SUFFIX[path.suffix.lower()]
    except KeyError:
        raise UnsupportedInput(f"Unsupported file type '{path.suffix}'. Supported: {sorted(FORMAT_BY_SUFFIX)}") from None


def guess_language(text: str) -> str:
    """HEURISTIC language guess: "hi", "hi-en" or "en". Pure, no network.

    - Devanagari words present: "hi" if Latin words are at most HI_MAX_LATIN_SHARE of all words, else "hi-en".
    - Roman script only: "hi-en" if it has 2+ distinct Hinglish marker words or 1 strong marker, else "en".
    """
    dev_words = len(DEVANAGARI_WORD.findall(text))
    latin_words = [w.lower() for w in LATIN_WORD.findall(text)]
    if dev_words:
        share = len(latin_words) / (dev_words + len(latin_words))
        return "hi" if share <= HI_MAX_LATIN_SHARE else "hi-en"
    markers = set(latin_words) & HINGLISH_MARKERS
    if len(markers) >= 2 or markers & STRONG_HINGLISH_MARKERS:
        return "hi-en"
    return "en"


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def read_pdf_text(path: Path) -> str:
    text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages).strip()
    if len(text) < MIN_PDF_TEXT_CHARS:
        raise NeedsOcrFallback(f"{path.name}: no usable text layer ({len(text)} chars). Needs OCR fallback (not implemented).")
    return text


def transcribe(client: SIEClient, path: Path) -> str:
    data = path.read_bytes()
    audio = {"data": data, "format": path.suffix.lower().lstrip(".")}

    def call() -> str:
        result = client.extract(SPEECH_MODEL, Item(audio=audio), instruction="Transcribe the audio verbatim.")
        return str(result["data"]["text"]).strip()

    return cached_text(SPEECH_MODEL, data, lambda: with_retry(call))


def html_table_to_text(html: str) -> str:
    """LightOnOCR returns an HTML <table>: one row per line, cells separated by ' | '.

    Seen live: rows sometimes separated by the literal characters backslash-r backslash-n, not real newlines.
    """
    text = html.replace("\\r\\n", "\n").replace("\\n", "\n")
    text = re.sub(r"</t[dh]>\s*<t[dh][^>]*>", " | ", text)
    text = re.sub(r"</tr>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip(" |") for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def ocr_image(client: SIEClient, path: Path) -> str:
    # The first OCR call can take minutes (cold start on SIE Serverless).
    data = path.read_bytes()
    suffix = path.suffix.lower()
    image = {"data": data, "format": "jpeg"} if suffix in {".jpg", ".jpeg"} else str(path)  # SDK converts png to JPEG

    def call() -> str:
        result = client.extract(OCR_MODEL, Item(images=[image]))
        entities = result.get("entities") or []
        if not entities:
            raise RuntimeError(f"OCR returned no text for {path.name}: error={result.get('error')}")
        return html_table_to_text(str(entities[0]["text"]))

    return cached_text(OCR_MODEL, data, lambda: with_retry(call))


def ingest(path: str | Path, client: SIEClient | None = None) -> IngestResult:
    """Turn one input file into plain text."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    fmt = detect_format(path)
    start = time.perf_counter()
    model: str | None = None
    if fmt == "text":
        text = read_text_file(path)
    elif fmt == "pdf":
        text = read_pdf_text(path)
    else:
        own_client = client is None
        client = client or make_client()
        try:
            if fmt == "voice":
                model, text = SPEECH_MODEL, transcribe(client, path)
            else:
                model, text = OCR_MODEL, ocr_image(client, path)
        finally:
            if own_client:
                client.close()
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return IngestResult(text=text, input_format=fmt, source_path=str(path), model=model, elapsed_ms=elapsed_ms)
