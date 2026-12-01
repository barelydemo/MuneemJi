"""Smoke test: photo of a handwritten chit -> text with an SIE OCR model.

Usage: python scripts/smoke/ocr.py <image.jpg> [model_id]
Default model: zai-org/GLM-OCR. Try also: lightonai/LightOnOCR-2-1B
The first call can take several minutes (cold start).
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sie_sdk import Item, SIEClient, SIEError

DEFAULT_MODEL = "zai-org/GLM-OCR"


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def image_input(path_arg: str) -> dict | str:
    """jpeg: send bytes as the SIE OCR docs show. png: pass the path; the SDK converts images to JPEG for transport."""
    path = Path(path_arg)
    if not path.is_file():
        sys.exit(f"ERROR: image file not found: {path}")
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return {"data": path.read_bytes(), "format": "jpeg"}
    if suffix == ".png":
        return str(path)
    sys.exit("ERROR: use a .jpg, .jpeg or .png image.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if len(sys.argv) not in (2, 3):
        sys.exit("Usage: python scripts/smoke/ocr.py <image.jpg|.png> [model_id]")
    image = image_input(sys.argv[1])
    model = sys.argv[2] if len(sys.argv) == 3 else DEFAULT_MODEL
    client = make_client()
    try:
        result = client.extract(model, Item(images=[image]))
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()

    entities = result.get("entities") or []
    print(f"Model: {model}\n")
    if not entities:
        print(f"No text returned. Raw data: {result.get('data')} error: {result.get('error')}")
        return
    print(entities[0]["text"])


if __name__ == "__main__":
    main()
