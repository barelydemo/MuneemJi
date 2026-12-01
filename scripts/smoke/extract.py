"""Smoke test: entity extraction (item, quantity, unit) on a mixed Devanagari + Hinglish order.

Usage: python scripts/smoke/extract.py
"""
import os
import sys

from dotenv import load_dotenv
from sie_sdk import Item, SIEClient, SIEError

MODEL = "urchade/gliner_multi-v2.1"
LABELS = ["item", "quantity", "unit"]
SAMPLE_ORDER = (
    "Bhaiya 2 box मैगी 12 wala bhej do, aur 5 kg आशीर्वाद आटा, "
    "3 packet Parle-G biscuit aur दो लीटर फॉर्च्यून तेल."
)


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    client = make_client()
    try:
        result = client.extract(MODEL, Item(text=SAMPLE_ORDER), labels=LABELS)
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()

    print(f"Input: {SAMPLE_ORDER}\n")
    entities = result.get("entities") or []
    if not entities:
        print("No entities found.")
    for ent in entities:
        print(f"{ent['label']:<10} {ent['score']:.3f}  {ent['text']}")


if __name__ == "__main__":
    main()
