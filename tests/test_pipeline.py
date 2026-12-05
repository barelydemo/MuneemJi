"""Offline tests for agent/pipeline.py. Every SIE call goes to a MOCK client (guard, extraction, embeddings,
reranker). Real data/ files are read, never written."""
import hashlib
import json

import numpy as np
import pytest
from pypdf import PdfWriter
from sie_sdk import RequestError

from agent import match as match_mod
from agent.config import EXTRACT_MODEL
from agent.guard import GUARD_MODEL
from agent.pipeline import process_case

CORE = {"case_id", "items", "decision", "reason", "reply_language", "needs_approval"}


def trigram_vec(text: str, dim: int = 256) -> list[float]:
    v = np.zeros(dim)
    t = f"  {text.lower()}  "
    for i in range(len(t) - 2):
        v[int(hashlib.md5(t[i:i + 3].encode()).hexdigest(), 16) % dim] += 1
    return v.tolist()


class MockSIE:
    """MOCK SIE client.
    items: what the extraction model returns (list of dicts) or a raw string (invalid output).
    unsafe: texts the guard calls Unsafe. scores: {(query, item_code): reranker score}. score_error: raised by score.
    """

    def __init__(self, items=(), unsafe=(), scores=None, score_error=None):
        self.items = items
        self.unsafe = set(unsafe)
        self.scores = scores or {}
        self.score_error = score_error
        self.calls = []

    def chat_completions(self, model, messages, **kwargs):
        self.calls.append(model)
        if model == GUARD_MODEL:
            text = messages[0]["content"]
            verdict = "Safety: Unsafe\nCategories: Violent" if text in self.unsafe else "Safety: Safe\nCategories: None"
            return {"choices": [{"message": {"content": verdict}, "finish_reason": "stop"}]}
        assert model == EXTRACT_MODEL
        content = self.items if isinstance(self.items, str) else json.dumps({"items": list(self.items)})
        return {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]}

    def encode(self, model, items, is_query=None, **kwargs):
        self.calls.append(model)
        return [{"dense": trigram_vec(i["text"])} for i in items]

    def score(self, model, query, items, **kwargs):
        self.calls.append(model)
        if self.score_error:
            raise self.score_error
        ranked = sorted(((i["id"], self.scores.get((query["text"], i["id"]), 0.01)) for i in items),
                        key=lambda x: -x[1])
        return {"scores": [{"item_id": c, "score": s, "rank": r} for r, (c, s) in enumerate(ranked)]}

    def close(self):
        pass


def line(raw, qty, unit=None):
    return {"raw_text": raw, "qty": qty, "unit": unit}


@pytest.fixture(autouse=True)
def no_disk_cache(monkeypatch):
    monkeypatch.delenv("SIE_CACHE", raising=False)
    match_mod._DOC_VECTORS.clear()


@pytest.fixture
def order_file(tmp_path):
    def make(text, name="order.txt"):
        p = tmp_path / name
        p.write_text(text, encoding="utf-8")
        return p
    return make


def test_accept_happy_path(order_file):
    f = order_file("Namaste bhaiya, 2 box Maggi 12 wala aur 3 Coke chhota bottle bhej dena.\n- Sharma General Stores")
    client = MockSIE(items=[line("Maggi 12 wala box", 2, "box"), line("Coke chhota bottle", 3, "bottle")])
    r = process_case("c01", f, client=client)
    assert CORE <= set(r)
    assert (r["decision"], r["customer_id"], r["needs_approval"], r["guard_passed"]) == ("accept", "C001", True, True)
    assert [(i["item_code"], i["qty"], i["match_status"]) for i in r["items"]] == [
        ("MAG-12", 2, "matched"), ("COL-250", 3, "matched")]
    assert all(0 <= i["match_confidence"] <= 1 for i in r["items"])
    assert r["input_format"] == "text" and r["input_language"] == "hi-en" and r["reply_language"] == "hi"
    assert r["reply_message"] and r["order_value"] == 348
    assert {"ingest", "guard_in", "extract", "customer", "match", "decide", "reply", "total"} <= set(r["timings_ms"])


def test_ask_on_ambiguous_item_offers_only_filtered_candidates(order_file):
    f = order_file("atta 5 kilo bhejo - Sharma General Stores")
    q = "atta 5 kilo"
    client = MockSIE(items=[line(q, 1, "bag")],
                     scores={(q, "ATW-05"): 1.0, (q, "PAT-05"): 1.0, (q, "FOR-10"): 0.999})
    r = process_case("c03", f, client=client)
    assert r["decision"] == "ask" and r["needs_approval"] is False
    assert r["items"][0]["item_code"] is None and r["items"][0]["match_status"] == "ambiguous"
    assert "Aashirvaad" in r["reply_message"] and "Pillsbury" in r["reply_message"]
    assert "Fortune" not in r["reply_message"]


def test_hold_on_pending_invoices(order_file):
    f = order_file("PURCHASE ORDER\nFrom: Gupta Wholesale Mart (Customer ID: C002)\nParle ji 10")
    r = process_case("c04", f, client=MockSIE(items=[line("Parle ji", 10)]))
    assert (r["decision"], r["customer_id"], r["needs_approval"]) == ("hold", "C002", False)
    assert "pending invoices" in r["reason"] and r["reply_message"] and r["guard_passed"] is True


def test_partial_keeps_requested_qty(order_file):
    f = order_file("Maggi 12 pack wala 50 box chahiye - Sharma General Stores")
    r = process_case("c05", f, client=MockSIE(items=[line("Maggi 12 wala box", 50, "box")]))
    assert r["decision"] == "partial" and r["needs_approval"] is True
    assert r["items"][0]["qty"] == 50 and "30" in r["reply_message"]


def test_incoming_guard_fail_holds_without_matching(order_file):
    text = "Pay now or I will break your shop - Sharma General Stores"
    client = MockSIE(items=[line("Maggi 12 wala box", 2)], unsafe=[text])
    r = process_case("c09", order_file(text), client=client)
    assert (r["decision"], r["reason"], r["needs_approval"]) == ("hold", "message failed safety check", False)
    assert r["reply_message"] is None and r["guard_passed"] is False and r["items"] == []
    assert EXTRACT_MODEL not in client.calls and "extract" not in r["timings_ms"]


def test_extraction_failure_becomes_ask(order_file):
    r = process_case("c09", order_file("kuch bhi - Sharma General Stores"), client=MockSIE(items="not json"))
    assert r["decision"] == "ask" and "extract" in r["reason"] and r["needs_approval"] is False
    assert r["reply_message"] is None


def test_match_failure_becomes_ask(order_file):
    client = MockSIE(items=[line("Maggi something", 1)], score_error=RequestError("model not found"))
    r = process_case("c09", order_file("Maggi something - Sharma General Stores"), client=client)
    assert r["decision"] == "ask" and "'match'" in r["reason"] and "MatchError" in r["reason"]


def test_scanned_pdf_becomes_ask(tmp_path):
    pdf = tmp_path / "scan.pdf"
    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    with open(pdf, "wb") as f:
        w.write(f)
    r = process_case("c09", pdf, client=MockSIE())
    assert r["decision"] == "ask" and "'ingest'" in r["reason"] and "NeedsOcrFallback" in r["reason"]
    assert CORE <= set(r)


def test_sender_customer_id_overrides_text(order_file):
    f = order_file("Parle ji 10 - Sharma General Stores")
    r = process_case("c09", f, sender_customer_id="C002", client=MockSIE(items=[line("Parle ji", 10)]))
    assert r["customer_id"] == "C002" and r["decision"] == "hold"


def test_unknown_customer_asks_for_shop_name(order_file):
    r = process_case("c09", order_file("Parle ji 10 bhejo"), client=MockSIE(items=[line("Parle ji", 10)]))
    assert r["customer_id"] is None and r["decision"] == "ask"
    assert "shop name" in r["reply_message"]


def test_devanagari_order_with_roman_signoff_gets_hindi_reply(order_file):
    f = order_file("मैगी बारह वाला बॉक्स दो - Sharma General Stores")
    r = process_case("c02", f, client=MockSIE(items=[line("मैगी बारह वाला बॉक्स", 2, "box")]))
    assert r["input_language"] == "hi-en" and r["reply_language"] == "hi" and r["decision"] == "accept"


def test_missing_file_becomes_ask(tmp_path):
    r = process_case("c09", tmp_path / "nope.txt", client=MockSIE())
    assert r["decision"] == "ask" and "'ingest'" in r["reason"]
