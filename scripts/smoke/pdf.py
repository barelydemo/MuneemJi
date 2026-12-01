"""Smoke test: PDF purchase order -> text with SIE docling.

Usage: python scripts/smoke/pdf.py <file.pdf> [model_id]
Default model: docling (listed by list_models; also docling:ocr for scanned PDFs).
Input format from the SDK docs: Item(document={"data": pdf_bytes, "format": "pdf"}).
The exact result shape was not documented, so this prints entities and data as returned.
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sie_sdk import Item, SIEClient, SIEError

DEFAULT_MODEL = "docling"


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if len(sys.argv) not in (2, 3):
        sys.exit("Usage: python scripts/smoke/pdf.py <file.pdf> [model_id]")
    path = Path(sys.argv[1])
    if not path.is_file() or path.suffix.lower() != ".pdf":
        sys.exit(f"ERROR: PDF file not found: {path}")
    model = sys.argv[2] if len(sys.argv) == 3 else DEFAULT_MODEL
    client = make_client()
    try:
        result = client.extract(model, Item(document={"data": path.read_bytes(), "format": "pdf"}))
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()

    print(f"Model: {model}")
    print(f"Result keys: {sorted(result.keys())}")
    if result.get("error"):
        print(f"error: {result['error']}")
    for ent in result.get("entities") or []:
        print(f"entity [{ent.get('label')}]: {ent.get('text')}")
    data = result.get("data")
    if data:
        print("data:")
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str)[:6000])


if __name__ == "__main__":
    main()
