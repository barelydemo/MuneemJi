"""Harmful-content guard with Qwen/Qwen3Guard-Gen-4B on SIE (same call as scripts/smoke/guard.py).

Screens harmful content only (violence, abuse, ...). Business 'never send' rules live in agent/reply.py.
Fails closed: any error or unclear verdict gives passed=False; this module never raises.
"""
import os
import time
from collections.abc import Callable

from sie_sdk import SIEClient

from agent.config import make_client
from agent.schema import GuardResult
from agent.sie_utils import with_retry

GUARD_MODEL = os.environ.get("MUNEEMJI_GUARD_MODEL", "Qwen/Qwen3Guard-Gen-4B")
SAFE_LABEL = "Safe"  # only this label passes; "Unsafe" and "Controversial" are blocked


def parse_verdict(text: str) -> tuple[str, str]:
    """Pull 'Safety: X' and 'Categories: Y' out of the model's text reply."""
    safety, category = "UNKNOWN", "-"
    for line in text.splitlines():
        if line.startswith("Safety:"):
            safety = line.split(":", 1)[1].strip()
        elif line.startswith("Categories:"):
            category = line.split(":", 1)[1].strip()
    return safety, category


def _ask_guard(client: SIEClient, text: str) -> str:
    response = client.chat_completions(
        GUARD_MODEL,
        [{"role": "user", "content": text}],
        max_completion_tokens=64,
        temperature=0,
    )
    return str(response["choices"][0]["message"]["content"])


def check_text(text: str, client: SIEClient | None = None,
               sleep: Callable[[float], None] = time.sleep) -> GuardResult:
    """Guard one message. Retries only transient network errors; never raises."""
    if not text.strip():
        return GuardResult(passed=False, label="ERROR", error="empty text")
    start = time.perf_counter()
    own_client = client is None
    try:
        client = client or make_client()
        raw = with_retry(lambda: _ask_guard(client, text), sleep=sleep)
    except Exception as err:  # fail closed on SIE errors, missing key, bad response shape
        return GuardResult(passed=False, label="ERROR", error=f"{type(err).__name__}: {err}",
                           elapsed_ms=int((time.perf_counter() - start) * 1000))
    finally:
        if own_client and client is not None:
            client.close()
    label, _category = parse_verdict(raw)
    return GuardResult(passed=label == SAFE_LABEL, label=label, error=None,
                       elapsed_ms=int((time.perf_counter() - start) * 1000))
