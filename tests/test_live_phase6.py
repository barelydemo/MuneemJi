"""Live Phase 6: run every available demo case end to end against SIE. Skipped unless RUN_LIVE=1. Needs SIE_API_KEY.

Checks that each case runs without crashing and returns a CONTRACT-valid result. It does NOT assert the
expected decisions: scripts/run_cases.py + eval/evaluate.py report those honestly.
Run: RUN_LIVE=1 python -m pytest tests/test_live_phase6.py -s
"""
import json
import os
import sys
from pathlib import Path

import pytest

from agent.pipeline import process_case
from agent.schema import CaseResult

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="live SIE test; set RUN_LIVE=1")

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "cases" / "inputs"
SENDERS = json.loads((ROOT / "cases" / "senders.json").read_text(encoding="utf-8"))
AVAILABLE = sorted(p for p in INPUTS.glob("c0*.*") if p.is_file())


@pytest.mark.parametrize("path", AVAILABLE, ids=[p.stem for p in AVAILABLE])
def test_live_case_runs_and_is_contract_valid(path):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    r = process_case(path.stem, path, sender_customer_id=SENDERS.get(path.stem))
    print(f"\n{path.stem}: {r['decision']} customer={r['customer_id']} items="
          f"{[(i['item_code'], i['qty'], i['match_status']) for i in r['items']]} timings={r['timings_ms']}")
    print(f"  reason: {r['reason']}\n  reply: {r['reply_message']}")
    CaseResult.model_validate({k: v for k, v in r.items() if k in CaseResult.model_fields})
    assert r["decision"] in ("accept", "partial", "hold", "ask", "out_of_stock")
