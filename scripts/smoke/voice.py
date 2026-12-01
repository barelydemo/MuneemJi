"""Smoke test: Hindi voice note -> text with SIE (Whisper).

Usage: python scripts/smoke/voice.py <audio file: .mp4, .ogg or .wav>
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sie_sdk import Item, SIEClient, SIEError

MODEL = "openai/whisper-large-v3-turbo"
ALLOWED_FORMATS = {"mp4", "ogg", "wav"}


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def read_audio(path_arg: str) -> tuple[bytes, str]:
    path = Path(path_arg)
    if not path.is_file():
        sys.exit(f"ERROR: audio file not found: {path}")
    fmt = path.suffix.lower().lstrip(".")
    if fmt not in ALLOWED_FORMATS:
        sys.exit(f"ERROR: unsupported format '.{fmt}'. Use one of: {sorted(ALLOWED_FORMATS)}")
    return path.read_bytes(), fmt


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/smoke/voice.py <audio file: .mp4, .ogg or .wav>")
    data, fmt = read_audio(sys.argv[1])
    client = make_client()
    try:
        result = client.extract(
            MODEL,
            Item(audio={"data": data, "format": fmt}),
            instruction="Transcribe the audio verbatim.",
        )
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()
    print(result["data"])


if __name__ == "__main__":
    main()
