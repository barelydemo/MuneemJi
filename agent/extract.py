"""Step 2: turn plain text into typed order fields with an SIE LLM and JSON-schema output.

Call format verified in Phase 1 (scripts/smoke/extract_llm.py): chat_completions with
response_format json_schema; JSON string in choices[0].message.content.
"""
import json
import time

from pydantic import ValidationError
from sie_sdk import SIEClient

from agent.config import EXTRACT_MODEL, make_client
from agent.schema import ExtractedOrder
from agent.sie_utils import cached_text, with_retry

# SIE rejects type arrays like ["string", "null"]; nullable fields must use anyOf.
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
Orders mix Hindi (Devanagari), Hinglish (Roman script) and English. The text may come from a voice transcript,
an OCR of a handwritten chit (one line per item, the ordered quantity may be in a separate column), or a typed purchase order.
For each product the buyer orders, output one item:
- raw_text: the product as the buyer named it, in the buyer's own words and script (do not translate), including brand, variant and pack size (for example "Maggi 12 wala", "Aashirvaad atta 10 kilo wala", "Aashirvaad atta 5 kg"). Do not include the ordered quantity.
- qty: how many units the buyer orders, as a number.
  A weight or volume (such as "5 kg", "1 litre") is a PACK SIZE only when the same item also has a separate count of packs: then the weight stays in raw_text and the count is qty ("आटा पांच किलो एक" -> qty 1; "atta 5 kg 10 bag" -> qty 10 bag).
  If there is no separate count, the weight or volume itself is the qty and unit ("5 kg आशीर्वाद आटा" -> qty 5, unit kg).
- unit: the unit of qty (for example box, carton, packet, bag, pouch, kg, litre), or null if the buyer gives none.
Convert number words in Hindi and English to digits: ek/एक = 1, do/दो = 2, teen/तीन = 3, chaar/चार = 4, paanch/पांच = 5, das/दस = 10, baara/बारा/बारह = 12, one = 1, two = 2, five = 5.
Ignore greetings, filler words (bhaiya, bhej do, aur), headers, addresses, payment terms and signatures. Do not invent products: only output products that appear in the text."""

MAX_ATTEMPTS = 2  # one retry on invalid output


class ExtractionError(RuntimeError):
    """The model did not return a valid order after the retry."""


def _ask_model(client: SIEClient, text: str) -> str:
    def call() -> str:
        response = client.chat_completions(
            EXTRACT_MODEL,
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
            max_completion_tokens=1024,
            temperature=0,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "order", "strict": True, "schema": ORDER_SCHEMA},
            },
        )
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ExtractionError(f"model stopped with finish_reason={choice.get('finish_reason')!r}")
        return str(choice["message"]["content"])

    return with_retry(call)


def parse_order(raw: str) -> ExtractedOrder:
    """Parse and validate the model's JSON. Raises ValueError (JSON) or ValidationError (shape)."""
    return ExtractedOrder.model_validate(json.loads(raw))


def extract_order_timed(text: str, client: SIEClient | None = None) -> tuple[ExtractedOrder, int]:
    """Extract an order and return it with elapsed_ms. Empty text gives an empty order (no model call)."""
    start = time.perf_counter()
    if not text.strip():
        return ExtractedOrder(items=[]), 0
    own_client = client is None
    client = client or make_client()
    last_error: Exception | None = None
    try:
        for attempt in range(MAX_ATTEMPTS):
            try:
                if attempt == 0:
                    raw = cached_text(EXTRACT_MODEL, text.encode("utf-8"), lambda: _ask_model(client, text))
                else:
                    raw = _ask_model(client, text)  # bypass the cache on retry
                order = parse_order(raw)
                return order, int((time.perf_counter() - start) * 1000)
            except (ValueError, ValidationError, ExtractionError) as err:
                last_error = err
    finally:
        if own_client:
            client.close()
    raise ExtractionError(f"no valid order after {MAX_ATTEMPTS} attempts: {last_error}")


def extract_order(text: str, client: SIEClient | None = None) -> ExtractedOrder:
    return extract_order_timed(text, client)[0]
