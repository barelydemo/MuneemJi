"""Live Phase 3 matching test against SIE (bge-m3 + Qwen3-Reranker-0.6B). Skipped unless RUN_LIVE=1.

Uses the thresholds in agent/config.py. Run: RUN_LIVE=1 python -m pytest tests/test_live_phase3.py -s
"""
import os
import sys
import time

import pytest

from agent.match import match_items
from agent.schema import ExtractedItem

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="live SIE test; set RUN_LIVE=1")

QUERIES = ["आटा 5 किलो", "Poodle-6", "Parde-G", "Head and Shoulders shampoo 180ml", "Maggi 12 wala box",
           "मैंगी बारावाला बॉक्स"]
FIVE_KG = {"ATW-05", "PAT-05"}


@pytest.fixture(scope="module")
def results():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    start = time.perf_counter()
    out = match_items([ExtractedItem(raw_text=q, qty=1) for q in QUERIES])
    print(f"\nmatch_items on {len(QUERIES)} queries: {(time.perf_counter() - start) * 1000:.0f} ms (includes catalogue embed)")
    for r in out:
        cands = ", ".join(f"{c.item_code} {c.score:.3f}" for c in r.candidates)
        print(f"  {r.raw_text!r}: {r.match_status} {r.item_code} by={r.decided_by} conf={r.match_confidence:.3f} [{cands}]")
    return dict(zip(QUERIES, out))


def test_generic_atta_is_ambiguous_between_5kg_brands_only(results):
    r = results["आटा 5 किलो"]
    assert r.match_status == "ambiguous"
    assert {c.item_code for c in r.candidates} == FIVE_KG


@pytest.mark.parametrize("query", ["Poodle-6", "Parde-G"])
def test_ocr_misreads_of_parle_g_never_a_wrong_brand(results, query):
    r = results[query]
    if r.match_status == "matched":
        assert r.item_code.startswith("PAR-")
    elif r.match_status == "ambiguous":
        assert all(c.item_code.startswith("PAR-") for c in r.candidates)
    else:
        assert r.match_status == "not_found"


def test_product_not_in_catalogue_is_not_found(results):
    assert results["Head and Shoulders shampoo 180ml"].match_status == "not_found"


def test_exact_alias_matches(results):
    r = results["Maggi 12 wala box"]
    assert (r.match_status, r.item_code, r.decided_by) == ("matched", "MAG-12", "exact")


def test_messy_voice_maggi_matches_mag12(results):
    r = results["मैंगी बारावाला बॉक्स"]
    assert (r.match_status, r.item_code) == ("matched", "MAG-12")
