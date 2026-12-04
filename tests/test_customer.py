"""Offline tests for agent/customer.py (real data/customers.csv, read only)."""
from pathlib import Path

import pytest

from agent.customer import load_customers, resolve_customer
from agent.schema import Customer

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def customers():
    return load_customers()


def test_load_customers_reads_all_rows(customers):
    assert sorted(customers) == ["C001", "C002", "C003", "C004", "C005", "C006"]
    assert customers["C002"].pending_invoices == 3


def test_customer_id_in_pdf_like_text(customers):
    text = "PURCHASE ORDER\nPO No: GWM-PO-0412\nFrom: Gupta Wholesale Mart (Customer ID: C002)\n1 Parle-G Biscuits 100g 10"
    assert resolve_customer(text, customers) == "C002"


def test_bare_id_token_wins_over_shop_name(customers):
    assert resolve_customer("C004 ka order, Sharma General Stores ke liye nahi", customers) == "C004"


def test_unknown_id_token_returns_none(customers):
    assert resolve_customer("Customer ID: C999", customers) is None


def test_shop_name_in_whatsapp_signoff(customers):
    text = "Bhaiya Maggi 12 pack wala 50 box chahiye, jaldi bhej do.\n- Sharma General Stores"
    assert resolve_customer(text, customers) == "C001"


def test_real_c01_input_resolves_to_c001(customers):
    text = (ROOT / "cases" / "inputs" / "c01.txt").read_text(encoding="utf-8")
    assert resolve_customer(text, customers) == "C001"


def test_name_match_ignores_case_and_punctuation(customers):
    assert resolve_customer("order from: GUPTA WHOLESALE-MART!!", customers) == "C002"


def test_unknown_shop_returns_none(customers):
    assert resolve_customer("2 box Maggi bhej do - Agarwal Medical Hall", customers) is None


def test_near_miss_spelling_matches(customers):
    assert resolve_customer("3 Coke bhejna. Sharma Genral Store", customers) == "C001"


def test_two_similar_shops_return_none():
    similar = {
        "X1": Customer(customer_id="X1", name="Sharma General Stores", credit_limit=1, outstanding=0, pending_invoices=0, last_payments="late 0/4"),
        "X2": Customer(customer_id="X2", name="Sharma General Store", credit_limit=1, outstanding=0, pending_invoices=0, last_payments="late 0/4"),
    }
    assert resolve_customer("order - Sharma Genral Stor", similar) is None


def test_two_ids_in_text_return_none(customers):
    assert resolve_customer("C001 and C002 both", customers) is None


def test_empty_text_returns_none(customers):
    assert resolve_customer("", customers) is None
