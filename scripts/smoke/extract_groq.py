"""Smoke test: the same order extraction as extract_llm.py, but on Groq (comparison only).

Usage: python scripts/smoke/extract_groq.py [model_id]
Default model: openai/gpt-oss-20b (Groq production model with strict json_schema support,
per console.groq.com/docs/structured-outputs). Key: LLM_API_KEY or GROQ_API_KEY in .env.
Uses httpx (already installed with sie-sdk), so no new dependency.
"""
import json
import os
import sys

import httpx
from dotenv import load_dotenv

from extract_llm import INPUTS, ORDER_SCHEMA, SYSTEM_PROMPT

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"


def get_api_key() -> str:
    load_dotenv()
    key = os.environ.get("LLM_API_KEY") or os.environ.get("GROQ_API_KEY")
    if not key:
        sys.exit("ERROR: set LLM_API_KEY (or GROQ_API_KEY) in .env to your Groq key.")
    return key


def extract_order(client: httpx.Client, model: str, text: str) -> tuple[str, str]:
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        "temperature": 0,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "order", "strict": True, "schema": ORDER_SCHEMA},
        },
    }
    response = client.post(GROQ_URL, json=body)
    if response.status_code != 200:
        sys.exit(f"ERROR: Groq returned HTTP {response.status_code}: {response.text[:500]}")
    choice = response.json()["choices"][0]
    return choice["message"]["content"], choice.get("finish_reason", "?")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    model = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL
    headers = {"Authorization": f"Bearer {get_api_key()}"}
    with httpx.Client(headers=headers, timeout=60) as client:
        for name, text in INPUTS.items():
            try:
                raw, finish = extract_order(client, model, text)
            except httpx.HTTPError as err:
                sys.exit(f"ERROR: network call to Groq failed ({type(err).__name__}): {err}")
            print(f"===== input {name}: {text}")
            print(f"finish_reason: {finish}")
            print(f"raw: {raw}")
            try:
                for item in json.loads(raw)["items"]:
                    print(f"  qty={item['qty']!s:<5} unit={item['unit']!s:<8} raw_text={item['raw_text']}")
            except (json.JSONDecodeError, KeyError, TypeError) as err:
                print(f"  PARSE ERROR: {err}")
            print()


if __name__ == "__main__":
    main()
