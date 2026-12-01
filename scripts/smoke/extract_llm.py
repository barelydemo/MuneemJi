"""Smoke test: LLM order extraction on SIE with JSON-schema constrained output.

Usage: python scripts/smoke/extract_llm.py [model_id] [input_text_file]
Default model: Qwen/Qwen3.8-27B-FP8 (8/8 on inputs a-c, see docs/SIE_NOTES.md; Qwen/Qwen3.5-4B scored 5/8).
With input_text_file, extracts that one text instead of the built-in inputs a-c.
Request format: chat_completions(..., response_format={"type": "json_schema", ...}),
from superlinked.com/docs/reference/api; JSON arrives in choices[0].message.content.
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sie_sdk import SIEClient, SIEError

DEFAULT_MODEL = "Qwen/Qwen3.8-27B-FP8"

ORDER_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "raw_text": {"type": "string"},
                    "qty": {"type": "number"},
                    # SIE backend rejects type arrays; null unions must use anyOf.
                    "unit": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                },
                "required": ["raw_text", "qty", "unit"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You extract order lines from messy WhatsApp orders sent to an Indian grocery distributor.
Orders mix Hindi (Devanagari), Hinglish (Roman script) and English.
For each product the buyer orders, output one item:
- raw_text: the product as the buyer named it, including brand, variant and pack size (for example "Maggi 12 wala", "Aashirvaad atta 10 kilo wala"). Do not include the ordered quantity.
- qty: how many units the buyer orders, as a number.
- unit: the unit of qty (for example box, carton, packet, kg, litre), or null if the buyer gives none.
Convert number words in Hindi and English to digits: ek/एक = 1, do/दो = 2, teen/तीन = 3, chaar/चार = 4, paanch/पांच = 5, das/दस = 10, baara/बारा/बारह = 12, one = 1, two = 2, five = 5.
Ignore greetings and filler words (bhaiya, bhej do, aur). Do not invent products."""

INPUTS = {
    "a": "Bhaiya 2 box मैगी 12 wala bhej do, aur 5 kg आशीर्वाद आटा, 3 packet Parle-G biscuit aur दो लीटर फॉर्च्यून तेल.",
    "b": "भाईयां मैंगी बारावाला बॉक्स दो भेजदो और आटा पांच किलो एक।",
    "c": "bhaiya do carton maggi masala aur ek aashirvaad atta 10 kilo wala",
}


def make_client() -> SIEClient:
    load_dotenv()
    api_key = os.environ.get("SIE_API_KEY")
    if not api_key:
        sys.exit("ERROR: SIE_API_KEY is not set. Add it to .env in the repo root (see .env.example).")
    return SIEClient(api_key=api_key)


def extract_order(client: SIEClient, model: str, text: str) -> tuple[str, str]:
    response = client.chat_completions(
        model,
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        max_completion_tokens=1024,
        temperature=0,
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "order", "strict": True, "schema": ORDER_SCHEMA},
        },
    )
    choice = response["choices"][0]
    return choice["message"]["content"], choice.get("finish_reason", "?")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    model = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL
    inputs = INPUTS
    if len(sys.argv) > 2:
        path = Path(sys.argv[2])
        if not path.is_file():
            sys.exit(f"ERROR: input text file not found: {path}")
        inputs = {path.stem: path.read_text(encoding="utf-8")}
    client = make_client()
    try:
        for name, text in inputs.items():
            raw, finish = extract_order(client, model, text)
            print(f"===== input {name}: {text}")
            print(f"finish_reason: {finish}")
            print(f"raw: {raw}")
            try:
                for item in json.loads(raw)["items"]:
                    print(f"  qty={item['qty']!s:<5} unit={item['unit']!s:<8} raw_text={item['raw_text']}")
            except (json.JSONDecodeError, KeyError, TypeError) as err:
                print(f"  PARSE ERROR: {err}")
            print()
    except SIEError as err:
        sys.exit(f"ERROR: SIE call failed ({type(err).__name__}): {err}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
