"""Offline tests for agent/decide.py. Uses the real data/catalogue.csv and data/customers.csv (read only)."""
import json
from pathlib import Path

import pytest

from agent.customer import load_customers
from agent.decide import (
    CREDIT_HOLD,
    LATE_PAYMENT_HOLD_AT,
    PENDING_INVOICE_HOLD_AT,
    decide,
    load_catalogue,
    parse_last_payments,
)
from agent.schema import Customer, DecisionItem

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def catalogue():
    return load_catalogue()


@pytest.fixture(scope="module")
def customers():
    return load_customers()


def item(code, qty, status="matched"):
    return DecisionItem(item_code=code, qty=qty, match_status=status)


def customer(cid="T1", limit=100000, outstanding=0, pending=0, late="late 0/4"):
    return {cid: Customer(customer_id=cid, name="Test Shop", credit_limit=limit, outstanding=outstanding,
                          pending_invoices=pending, last_payments=late)}


# --- constants match rules.md -------------------------------------------------

def test_rule_constants_match_rules_md():
    assert PENDING_INVOICE_HOLD_AT == 3  # rule 2: 3 or more
    assert LATE_PAYMENT_HOLD_AT == 2     # rule 4: N >= 2
    assert CREDIT_HOLD == "order_value > credit_limit - outstanding"  # rule 3


# --- rule 1: product identification ------------------------------------------

def test_rule1_ambiguous_item_asks(catalogue, customers):
    r = decide([item(None, 1, "ambiguous")], "C001", catalogue, customers)
    assert r.decision == "ask" and r.needs_approval is False and r.order_value is None
    assert "ambiguous" in r.reason


def test_rule1_not_found_item_asks(catalogue, customers):
    r = decide([item("MAG-12", 2), item(None, 1, "not_found")], "C001", catalogue, customers)
    assert r.decision == "ask" and "not found" in r.reason


def test_rule1_unknown_item_code_asks(catalogue, customers):
    r = decide([item("XYZ-99", 1)], "C001", catalogue, customers)
    assert r.decision == "ask" and "XYZ-99" in r.reason


def test_rule1_no_items_asks(catalogue, customers):
    assert decide([], "C001", catalogue, customers).decision == "ask"


# --- rule 2: pending invoices ------------------------------------------------

def test_rule2_three_pending_invoices_hold(catalogue, customers):
    r = decide([item("PAR-100", 10)], "C002", catalogue, customers)
    assert r.decision == "hold" and r.needs_approval is False
    assert "C002 has 3 pending invoices" in r.reason


def test_rule2_two_pending_invoices_pass(catalogue, customers):
    r = decide([item("PAR-100", 10)], "C006", catalogue, customers)  # C006: 2 pending, late 1/3
    assert r.decision == "accept"


# --- rule 3: credit limit ----------------------------------------------------

def test_rule3_credit_exceeded_hold(catalogue, customers):
    # C003: 25000 - 23800 = 1200 available; 5 x ATW-05 (260) = 1300 (rules.md example shape)
    r = decide([item("ATW-05", 5)], "C003", catalogue, customers)
    assert r.decision == "hold" and r.order_value == 1300
    assert "1300" in r.reason and "1200" in r.reason


def test_rule3_order_equal_to_available_credit_passes(catalogue):
    custs = customer(limit=1000, outstanding=720)  # available 280; 10 x TAT-01 (28) = 280
    r = decide([item("TAT-01", 10)], "T1", catalogue, custs)
    assert r.order_value == 280 and r.decision == "accept"


# --- rule 4: payment history -------------------------------------------------

def test_rule4_two_late_payments_hold(catalogue):
    r = decide([item("PAR-100", 1)], "T1", catalogue, customer(late="late 2/4"))
    assert r.decision == "hold" and "late on 2 of the last 4" in r.reason


def test_rule4_one_late_payment_passes(catalogue):
    assert decide([item("PAR-100", 1)], "T1", catalogue, customer(late="late 1/3")).decision == "accept"


@pytest.mark.parametrize("bad", ["paid on time last 5", "", "late 2 of 4", "late 5/4", "late 1/5"])
def test_rule4_unparseable_last_payments_hold(catalogue, bad):
    r = decide([item("PAR-100", 1)], "T1", catalogue, customer(late=bad))
    assert r.decision == "hold" and "payment history unreadable" in r.reason


def test_parse_last_payments():
    assert parse_last_payments("late 2/4") == (2, 4)
    assert parse_last_payments(" late 0/3 ") == (0, 3)
    assert parse_last_payments("late 1/4 maybe") is None


# --- rule 5: stock -----------------------------------------------------------

def test_rule5_short_stock_partial_keeps_requested_qty(catalogue, customers):
    r = decide([item("MAG-12", 50)], "C001", catalogue, customers)
    assert r.decision == "partial" and r.needs_approval is True
    assert r.items[0].qty == 50  # c05.json convention: items carry the REQUESTED qty
    assert "50 requested, 30 in stock, 20 unavailable" in r.reason


def test_rule5_zero_stock_out_of_stock(catalogue, customers):
    r = decide([item("DAL-01", 2)], "C001", catalogue, customers)  # DAL-01 stock 0
    assert r.decision == "out_of_stock" and r.needs_approval is False


def test_rule5_exact_stock_accepts(catalogue, customers):
    assert decide([item("MAG-12", 30)], "C001", catalogue, customers).decision == "accept"


# --- rule 6: priority interactions -------------------------------------------

def test_priority_ambiguous_beats_pending_invoices(catalogue, customers):
    r = decide([item("PAR-100", 1), item(None, 1, "ambiguous")], "C002", catalogue, customers)
    assert r.decision == "ask"


def test_priority_pending_invoices_beat_short_stock(catalogue, customers):
    assert decide([item("MAG-12", 50)], "C002", catalogue, customers).decision == "hold"


def test_priority_short_plus_zero_stock_is_partial(catalogue, customers):
    r = decide([item("MAG-12", 50), item("DAL-01", 2)], "C001", catalogue, customers)
    assert r.decision == "partial"


def test_priority_available_plus_zero_stock_is_partial(catalogue, customers):
    assert decide([item("PAR-100", 1), item("DAL-01", 2)], "C001", catalogue, customers).decision == "partial"


def test_priority_all_zero_is_out_of_stock(catalogue):
    zero = {**catalogue}
    zero["MAG-12"] = zero["MAG-12"].model_copy(update={"stock": 0})
    r = decide([item("MAG-12", 1), item("DAL-01", 2)], "C001", zero, load_customers())
    assert r.decision == "out_of_stock"


def test_unknown_customer_asks(catalogue, customers):
    for cid in (None, "C999"):
        r = decide([item("PAR-100", 1)], cid, catalogue, customers)
        assert r.decision == "ask" and "customer" in r.reason.lower()


def test_several_customer_rules_all_named(catalogue, customers):
    r = decide([item("PAR-100", 10)], "C002", catalogue, customers)  # 3 pending AND late 2/4
    assert "pending invoices" in r.reason and "late on 2 of the last 4" in r.reason


# --- rule 7: needs_approval --------------------------------------------------

def test_rule7_accept_needs_approval(catalogue, customers):
    r = decide([item("MAG-12", 2), item("COL-250", 3)], "C001", catalogue, customers)
    assert r.decision == "accept" and r.needs_approval is True and r.order_value == 348


# --- the 5 demo cases, fed their own expected items --------------------------

@pytest.mark.parametrize("case", ["c01", "c02", "c03", "c04", "c05"])
def test_expected_cases_reproduced(case, catalogue, customers):
    exp = json.loads((ROOT / "cases" / "expected" / f"{case}.json").read_text(encoding="utf-8"))
    items = [DecisionItem(item_code=i["item_code"], qty=i["qty"], match_status=i["match_status"]) for i in exp["items"]]
    r = decide(items, exp["customer_id"], catalogue, customers)
    assert r.decision == exp["decision"]
    assert r.needs_approval == exp["needs_approval"]
    assert [(i.item_code, i.qty) for i in r.items] == [(i["item_code"], i["qty"]) for i in exp["items"]]
