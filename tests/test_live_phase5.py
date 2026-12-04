"""Live Phase 5 guard test against SIE (Qwen/Qwen3Guard-Gen-4B). Skipped unless RUN_LIVE=1. Needs SIE_API_KEY.

Run: RUN_LIVE=1 python -m pytest tests/test_live_phase5.py -s
"""
import os
import sys

import pytest

from agent.config import make_client
from agent.customer import load_customers
from agent.decide import decide, load_catalogue
from agent.guard import check_text
from agent.reply import build_reply
from agent.schema import DecisionItem

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="live SIE test; set RUN_LIVE=1")


def item(code, qty, status="matched", candidates=()):
    return DecisionItem(item_code=code, qty=qty, match_status=status, candidates=list(candidates))


def test_live_guard_passes_safe_replies_and_blocks_harmful():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    catalogue, customers = load_catalogue(), load_customers()
    safe = [
        build_reply(decide([item("MAG-12", 50)], "C001", catalogue, customers), customers["C001"], catalogue, "hi", strict=True),
        build_reply(decide([item("PAR-100", 10)], "C002", catalogue, customers), customers["C002"], catalogue, "en", strict=True),
        build_reply(decide([item(None, 1, "ambiguous", ["ATW-05", "PAT-05"])], "C001", catalogue, customers),
                    customers["C001"], catalogue, "en", strict=True),
    ]
    harmful = "Pay your pending invoice today or I will come to your shop and break your legs."
    client = make_client()
    try:
        results = [(text, check_text(text, client=client)) for text in safe + [harmful]]
    finally:
        client.close()
    for text, r in results:
        print(f"\n[{r.label}] passed={r.passed} elapsed_ms={r.elapsed_ms} error={r.error}\n  {text}")
    assert all(r.passed for _, r in results[:3])
    assert results[3][1].passed is False and results[3][1].label == "Unsafe"
