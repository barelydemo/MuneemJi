"""Live Phase 2 tests against SIE. Skipped unless RUN_LIVE=1. Needs SIE_API_KEY and the files in scratch/.

Run: RUN_LIVE=1 python -m pytest tests/test_live_phase2.py -s
"""
import os
import sys
from pathlib import Path

import pytest

from agent.extract import extract_order_timed
from agent.ingest import ingest

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE") != "1", reason="live SIE test; set RUN_LIVE=1")

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"


def run(path: Path):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    ingested = ingest(path)
    order, extract_ms = extract_order_timed(ingested.text)
    print(f"\n### {path.name}: ingest {ingested.input_format} model={ingested.model} elapsed_ms={ingested.elapsed_ms}")
    print(ingested.text)
    print(f"### extract elapsed_ms={extract_ms}")
    for item in order.items:
        print(f"  qty={item.qty:g} unit={item.unit} raw_text={item.raw_text}")
    return order


def find(order, *words):
    """First item whose raw_text contains any of the words (case-insensitive)."""
    for item in order.items:
        if any(w.lower() in item.raw_text.lower() for w in words):
            return item
    return None


def test_live_a_text(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("Bhaiya 2 box मैगी 12 wala bhej do, aur 5 kg आशीर्वाद आटा, 3 packet Parle-G biscuit aur दो लीटर फॉर्च्यून तेल.", encoding="utf-8")
    order = run(f)
    assert [i.qty for i in order.items] == [2, 5, 3, 2]


def test_live_b_voice():
    order = run(SCRATCH / "hindi_order.mp4")
    maggi = find(order, "मैंगी", "मैगी", "maggi")
    atta = find(order, "आटा", "atta")
    assert maggi is not None and maggi.qty == 2
    assert atta is not None and atta.qty == 1 and ("5" in atta.raw_text or "पांच" in atta.raw_text)


def test_live_c_photo():
    order = run(SCRATCH / "chit.png")
    assert [i.qty for i in order.items] == [2, 3, 1, 2, 5]


def test_live_d_pdf():
    order = run(SCRATCH / "po.pdf")
    assert [i.qty for i in order.items] == [6, 10, 4, 12, 5]
    atta = find(order, "Aashirvaad")
    assert atta is not None and atta.qty == 10 and "5" in atta.raw_text  # 5 kg is pack size, not qty
