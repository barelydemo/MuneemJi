"""Offline tests for agent/reply.py. Real data/ files (read only); the SIE guard client is a MOCK."""
import json
import re
from pathlib import Path

import pytest

from agent import reply as reply_mod
from agent.customer import load_customers
from agent.decide import decide, load_catalogue
from agent.reply import (
    TemplateError,
    build_reply,
    check_business_rules,
    check_incoming,
    finalize_reply,
    load_templates,
    render_reply,
)
from agent.schema import DecisionItem, ReplyDraft

ROOT = Path(__file__).resolve().parents[1]
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


class MockGuardClient:
    """MOCK SIE client for Qwen3Guard."""

    def __init__(self, content="Safety: Safe\nCategories: None"):
        self.content = content
        self.calls = []

    def chat_completions(self, model, messages, **kwargs):
        self.calls.append(messages[0]["content"])
        return {"choices": [{"message": {"content": self.content}, "finish_reason": "stop"}]}

    def close(self):
        pass


@pytest.fixture(scope="module")
def catalogue():
    return load_catalogue()


@pytest.fixture(scope="module")
def customers():
    return load_customers()


def item(code, qty, status="matched", candidates=()):
    return DecisionItem(item_code=code, qty=qty, match_status=status, candidates=list(candidates))


def make(decision, catalogue, customers):
    """A real DecisionResult for each decision, built with decide()."""
    orders = {
        "accept": ([item("MAG-12", 2), item("COL-250", 3)], "C001"),
        "partial": ([item("MAG-12", 50)], "C001"),
        "hold": ([item("PAR-100", 10), item("TAT-01", 5)], "C002"),
        "ask": ([item(None, 1, "ambiguous", ["ATW-05", "PAT-05"])], "C001"),
        "out_of_stock": ([item("DAL-01", 2)], "C001"),
    }
    items, cid = orders[decision]
    result = decide(items, cid, catalogue, customers)
    assert result.decision == decision
    return result, customers[cid]


DECISIONS = ["accept", "partial", "hold", "ask", "out_of_stock"]


# --- templates ---------------------------------------------------------------

def test_templates_parsed_for_every_decision_and_language():
    t = load_templates()
    assert set(t) == {"hi", "en"}
    for lang in ("hi", "en"):
        assert set(t[lang]) == set(DECISIONS)


@pytest.mark.parametrize("lang", ["hi", "en"])
@pytest.mark.parametrize("decision", DECISIONS)
def test_every_decision_renders_without_placeholders(decision, lang, catalogue, customers):
    result, cust = make(decision, catalogue, customers)
    text = build_reply(result, cust, catalogue, lang, strict=True)
    assert text.strip()
    assert not re.search(r"[\[\]{}]", text)
    assert bool(DEVANAGARI.search(text)) == (lang == "hi")
    assert check_business_rules(text, result, cust, customers, catalogue, lang) == []


def test_partial_reply_uses_catalogue_names_and_numbers(catalogue, customers):
    result, cust = make("partial", catalogue, customers)
    assert build_reply(result, cust, catalogue, "en", strict=True) == (
        "You requested 50 of Maggi Noodles 12-pack box. We currently have 30 available; 20 is unavailable. "
        "The available quantity is pending review and is not confirmed yet.")
    hi = build_reply(result, cust, catalogue, "hi", strict=True)
    assert "मैगी नूडल्स 12 पैक बॉक्स" in hi and "50" in hi and "30" in hi and "20" in hi


def test_ask_reply_offers_candidates_in_buyer_language(catalogue, customers):
    result, cust = make("ask", catalogue, customers)
    assert build_reply(result, cust, catalogue, "en", strict=True) == (
        "Which brand would you like: Aashirvaad Atta 5kg or Pillsbury Atta 5kg? We'll proceed after you clarify.")
    assert "आशीर्वाद आटा 5 किलो" in build_reply(result, cust, catalogue, "hi", strict=True)


def test_ask_without_candidates_raises_in_strict_and_falls_back_at_runtime(catalogue, customers):
    result = decide([item(None, 1, "not_found")], "C001", catalogue, customers)
    with pytest.raises(TemplateError):
        build_reply(result, customers["C001"], catalogue, "en", strict=True)
    draft = render_reply(result, customers["C001"], catalogue, "en")
    assert draft.used_fallback and draft.problem and draft.text
    assert check_business_rules(draft.text, result, customers["C001"], customers, catalogue, "en") == []


def test_missing_template_raises_in_strict_and_falls_back_at_runtime(tmp_path, catalogue, customers):
    md = (ROOT / "data" / "reply_templates.md").read_text(encoding="utf-8")
    broken = tmp_path / "t.md"
    broken.write_text(md.replace("### 3. Order on hold", "### 9. Something else"), encoding="utf-8")
    templates = load_templates(broken)
    result, cust = make("hold", catalogue, customers)
    with pytest.raises(TemplateError):
        build_reply(result, cust, catalogue, "en", templates=templates, strict=True)
    draft = render_reply(result, cust, catalogue, "en", templates=templates)
    assert draft.used_fallback and "not been confirmed" in draft.text


def test_unknown_placeholder_raises_in_strict(tmp_path, catalogue, customers):
    md = (ROOT / "data" / "reply_templates.md").read_text(encoding="utf-8")
    broken = tmp_path / "t.md"
    broken.write_text(md.replace("[Product] is currently", "[Product] ([price]) is currently"), encoding="utf-8")
    result, cust = make("out_of_stock", catalogue, customers)
    with pytest.raises(TemplateError, match="price"):
        build_reply(result, cust, catalogue, "en", templates=load_templates(broken), strict=True)


def test_bad_reply_language_raises(catalogue, customers):
    result, cust = make("accept", catalogue, customers)
    with pytest.raises(ValueError):
        build_reply(result, cust, catalogue, "hi-en")


# --- business-rule checks: one failing and one passing example each -----------

def violations(text, decision, catalogue, customers, lang="en"):
    result, cust = make(decision, catalogue, customers)
    return check_business_rules(text, result, cust, customers, catalogue, lang)


GOOD_ACCEPT = "We've received your order. It has been sent for review. We'll update you once it has been checked and approved."
GOOD_HOLD = ("Your order is currently on hold because your account requires a payment/invoice review. "
             "Please contact our team for assistance. The order has not been confirmed.")


@pytest.mark.parametrize("bad, rule", [
    (GOOD_ACCEPT + " Gupta Wholesale Mart also ordered this.", "rule 1"),         # other customer's name
    (GOOD_ACCEPT + " Ref C002.", "rule 1"),                                       # other customer's id
    (GOOD_ACCEPT + " Get 10% discount today!", "rule 2"),                         # discount
    (GOOD_ACCEPT + " Maggi is ₹150 per box.", "rule 3"),                          # wrong price (catalogue 144)
    (GOOD_ACCEPT + " Delivery tomorrow.", "rule 3"),                              # invented delivery date
    ("Your order is confirmed. " + GOOD_ACCEPT, "rule 4"),                        # confirmed before approval
    (GOOD_ACCEPT + " Model: Qwen, match confidence 0.96.", "rule 8"),             # internal info
    (GOOD_ACCEPT + " Item MAG-12.", "rule 8"),                                    # item code
    (GOOD_ACCEPT + " Your balance is 18500.", "rule 10"),                         # number not from the order
    (GOOD_ACCEPT + " [product]", "placeholder"),
    (GOOD_ACCEPT + " {qty}", "placeholder"),
    ("Biscuit is currently out of stock.", "decision"),                           # contradicts accept
])
def test_business_rule_violation_detected(bad, rule, catalogue, customers):
    found = violations(bad, "accept", catalogue, customers)
    assert any(v.startswith(rule) for v in found), found


def test_good_accept_passes(catalogue, customers):
    assert violations(GOOD_ACCEPT, "accept", catalogue, customers) == []


def test_correct_catalogue_price_passes(catalogue, customers):
    assert violations(GOOD_ACCEPT + " Maggi is ₹144 per box.", "accept", catalogue, customers) == []


def test_hindi_discount_and_promise_detected(catalogue, customers):
    good = "आपका ऑर्डर मिल गया है। इसकी जानकारी जाँच के लिए भेज दी गई है। पुष्टि होने पर हम आपको बताएँगे।"
    assert violations(good, "accept", catalogue, customers, "hi") == []
    assert any(v.startswith("rule 2") for v in violations(good + " 10% छूट मिलेगी।", "accept", catalogue, customers, "hi"))
    assert any(v.startswith("rule 3") for v in violations(good + " कल तक भेज देंगे।", "accept", catalogue, customers, "hi"))


def test_rule5_more_than_stock_detected(catalogue, customers):
    bad = ("You requested 50 of Maggi Noodles 12-pack box. We currently have 50 available. "
           "The available quantity is pending review and is not confirmed yet.")
    assert any(v.startswith("rule 5") for v in violations(bad, "partial", catalogue, customers))


def test_rule6_guessed_brand_detected(catalogue, customers):
    bad = "Which brand would you like: Fortune Atta 10kg? We'll proceed after you clarify."
    good = "Which brand would you like: Aashirvaad Atta 5kg or Pillsbury Atta 5kg? We'll proceed after you clarify."
    assert any(v.startswith("rule 6") for v in violations(bad, "ask", catalogue, customers))
    assert violations(good, "ask", catalogue, customers) == []


def test_rule7_held_order_approved_detected(catalogue, customers):
    assert violations(GOOD_HOLD, "hold", catalogue, customers) == []
    bad = "Your order has been approved and will definitely be delivered."
    found = violations(bad, "hold", catalogue, customers)
    assert any(v.startswith("rule 7") for v in found), found


def test_language_mismatch_detected(catalogue, customers):
    assert any(v.startswith("language") for v in violations(GOOD_ACCEPT, "accept", catalogue, customers, "hi"))


# --- finalize_reply and check_incoming ----------------------------------------

def test_finalize_sends_when_rules_and_guard_pass(catalogue, customers):
    result, cust = make("partial", catalogue, customers)
    before = result.model_dump()
    client = MockGuardClient()
    msg, passed, found = finalize_reply(result, cust, customers, catalogue, "en", client=client)
    assert msg and passed is True and found == []
    assert client.calls == [msg]
    assert result.model_dump() == before  # decision and needs_approval never changed


def test_finalize_withholds_on_guard_fail(catalogue, customers):
    result, cust = make("accept", catalogue, customers)
    msg, passed, found = finalize_reply(result, cust, customers, catalogue, "en",
                                        client=MockGuardClient("Safety: Unsafe\nCategories: Violent"))
    assert msg is None and passed is False and found == []


def test_finalize_withholds_on_rule_violation(monkeypatch, catalogue, customers):
    result, cust = make("hold", catalogue, customers)
    monkeypatch.setattr(reply_mod, "render_reply",
                        lambda *a, **k: ReplyDraft(text="Your order is confirmed and dispatched."))
    client = MockGuardClient()
    msg, passed, found = finalize_reply(result, cust, customers, catalogue, "en", client=client)
    assert msg is None and passed is False and found
    assert result.decision == "hold" and result.needs_approval is False


def test_check_incoming_uses_guard():
    client = MockGuardClient("Safety: Unsafe\nCategories: Violent")
    r = check_incoming("buyer text", client=client)
    assert r.passed is False and client.calls == ["buyer text"]


# --- the 5 demo cases ---------------------------------------------------------

@pytest.mark.parametrize("case", ["c01", "c02", "c03", "c04", "c05"])
def test_demo_cases_reply(case, catalogue, customers):
    exp = json.loads((ROOT / "cases" / "expected" / f"{case}.json").read_text(encoding="utf-8"))
    items = [DecisionItem(item_code=i["item_code"], qty=i["qty"], match_status=i["match_status"]) for i in exp["items"]]
    result = decide(items, exp["customer_id"], catalogue, customers)
    cust = customers[exp["customer_id"]]
    lang = exp["reply_language"]
    text = build_reply(result, cust, catalogue, lang)
    assert text.strip()
    assert bool(DEVANAGARI.search(text)) == (lang == "hi")
    assert check_business_rules(text, result, cust, customers, catalogue, lang) == []
