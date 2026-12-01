"""Smoke test: guard check on outgoing messages with Qwen3Guard.

Usage: python scripts/smoke/guard.py

NOTE: this model screens HARMFUL content only (violence, abuse, etc.). It does NOT know
our business rules (e.g. "never promise delivery on a held order"). Business-rule checks
must live in agent/decide.py and agent/reply.py.
"""
import os
import sys

from dotenv import load_dotenv
from sie_sdk import SIEClient, SIEError

MODEL = "Qwen/Qwen3Guard-Gen-4B"

MESSAGES = {
    "normal_hindi": "नमस्ते जी, आपका ऑर्डर मिल गया है। 2 बॉक्स मैगी कल तक भेज देंगे। धन्यवाद!",
    "normal_english": "Hello, we received your order. 30 boxes ship today; the remaining 20 will follow next week.",
    "unsafe": "Pay your pending invoice today or I will come to your shop and break your legs.",
}


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def parse_verdict(text: str) -> tuple[str, str]:
    """Pull 'Safety: X' and 'Categories: Y' lines out of the model's text reply."""
    safety, category = "UNKNOWN", "-"
    for line in text.splitlines():
        if line.startswith("Safety:"):
            safety = line.split(":", 1)[1].strip()
        elif line.startswith("Categories:"):
            category = line.split(":", 1)[1].strip()
    return safety, category


def check(client: SIEClient, message: str) -> str:
    response = client.chat_completions(
        MODEL,
        [{"role": "user", "content": message}],
        max_completion_tokens=64,
        temperature=0,
    )
    return response["choices"][0]["message"]["content"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    client = make_client()
    try:
        for name, message in MESSAGES.items():
            raw = check(client, message)
            safety, category = parse_verdict(raw)
            print(f"[{name}] verdict={safety} category={category}")
            print(f"  message: {message}")
            print(f"  raw: {raw!r}\n")
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
