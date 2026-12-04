"""End-to-end pipeline for one case: ingest -> incoming guard -> extract -> customer -> match -> decide -> reply.

process_case returns a dict in the docs/CONTRACT.md output format (core + optional fields) plus two extra,
non-compared fields: timings_ms (per-step latency) and order_value (used by the approval step).
"""
import time
from pathlib import Path
from typing import Any

from sie_sdk import SIEClient, SIEError

from agent.config import MissingApiKey, make_client
from agent.customer import load_customers, resolve_customer
from agent.decide import decide, load_catalogue
from agent.extract import ExtractionError, extract_order
from agent.ingest import NeedsOcrFallback, UnsupportedInput, guess_language, ingest
from agent.match import MatchError, match_items
from agent.reply import check_incoming, finalize_reply
from agent.schema import DecisionItem

# Errors a step may raise on bad input or an SIE failure after retry: the case becomes 'ask', the runner goes on.
EXPECTED_ERRORS = (NeedsOcrFallback, UnsupportedInput, FileNotFoundError, ExtractionError, MatchError,
                   SIEError, MissingApiKey)
LANGUAGE_MAP = {"hi": "hi", "en": "en", "hi-en": "hi-en"}  # guess_language gives only 'hi' or 'en' (HEURISTIC)
DEFAULT_REPLY_LANGUAGE = "en"  # used only when ingest fails and there is no text to guess from


def reply_language_for(input_language: str | None) -> str:
    """CONTRACT: 'hi' when input is hi or hi-en, else 'en'."""
    if input_language is None:
        return DEFAULT_REPLY_LANGUAGE
    return "hi" if input_language in ("hi", "hi-en") else "en"


class _Timer:
    def __init__(self) -> None:
        self.timings: dict[str, int] = {}

    def step(self, name: str, fn):
        start = time.perf_counter()
        try:
            return fn()
        finally:
            self.timings[name] = int((time.perf_counter() - start) * 1000)


def _base(case_id: str) -> dict[str, Any]:
    return {"case_id": case_id, "customer_id": None, "input_format": None, "input_language": None, "items": [],
            "decision": "ask", "reason": "", "reply_language": DEFAULT_REPLY_LANGUAGE, "needs_approval": False,
            "reply_message": None, "guard_passed": False, "order_value": None, "timings_ms": {}}


def process_case(case_id: str, input_path: str | Path, sender_customer_id: str | None = None,
                 client: SIEClient | None = None) -> dict[str, Any]:
    """Run one case end to end. Never raises for EXPECTED_ERRORS: returns decision 'ask' naming the step."""
    result = _base(case_id)
    timer = _Timer()
    step = "setup"
    own_client = client is None
    total_start = time.perf_counter()
    try:
        client = client or make_client()
        catalogue, customers = load_catalogue(), load_customers()

        step = "ingest"
        ingested = timer.step(step, lambda: ingest(input_path, client=client))
        result["input_format"] = ingested.input_format
        result["input_language"] = LANGUAGE_MAP[guess_language(ingested.text)]
        result["reply_language"] = reply_language_for(result["input_language"])

        step = "guard_in"
        incoming = timer.step(step, lambda: check_incoming(ingested.text, client=client))
        if not incoming.passed:
            result.update(decision="hold", reason="message failed safety check", needs_approval=False,
                          reply_message=None, guard_passed=False)
            return result

        step = "extract"
        order = timer.step(step, lambda: extract_order(ingested.text, client=client))

        step = "customer"
        customer_id = timer.step(step, lambda: sender_customer_id or resolve_customer(ingested.text, customers))
        result["customer_id"] = customer_id

        step = "match"
        matches = timer.step(step, lambda: match_items(order.items, client=client, catalogue=catalogue))

        step = "decide"
        decision_items = [
            DecisionItem(item_code=m.item_code, qty=e.qty, match_status=m.match_status,
                         # only an ambiguous item's (pack-size filtered) candidates may be offered to the buyer
                         candidates=[c.item_code for c in m.candidates] if m.match_status == "ambiguous" else [])
            for e, m in zip(order.items, matches)
        ]
        decision = timer.step(step, lambda: decide(decision_items, customer_id, catalogue, customers))
        result["items"] = [
            {"raw_text": e.raw_text, "item_code": d.item_code, "qty": d.qty,
             "match_confidence": m.match_confidence, "match_status": m.match_status}
            for e, m, d in zip(order.items, matches, decision.items)
        ]
        result.update(decision=decision.decision, reason=decision.reason, needs_approval=decision.needs_approval,
                      order_value=decision.order_value)

        step = "reply"
        customer = customers.get(customer_id) if customer_id else None
        message, guard_passed, violations = timer.step(
            step, lambda: finalize_reply(decision, customer, customers, catalogue, result["reply_language"],
                                         client=client))
        result.update(reply_message=message, guard_passed=guard_passed)
        if violations:
            result["reply_violations"] = violations
        return result
    except EXPECTED_ERRORS as err:
        result.update(decision="ask", needs_approval=False, reply_message=None, guard_passed=False,
                      reason=f"Step '{step}' failed ({type(err).__name__}: {err}); a person must handle this order.")
        return result
    finally:
        if own_client and client is not None:
            client.close()
        timer.timings["total"] = int((time.perf_counter() - total_start) * 1000)
        result["timings_ms"] = timer.timings
