"""Step 4: apply the business rules in data/rules.md (Draft 1) to a matched order.

Every rule is coded here by hand; rules.md is NOT parsed at runtime. Rule numbers refer to rules.md.
"""
import csv
import re
from pathlib import Path

from agent.schema import CatalogueItem, Customer, Decision, DecisionItem, DecisionResult

CATALOGUE_CSV = Path(__file__).resolve().parents[1] / "data" / "catalogue.csv"

# rule 1: an order can only proceed when every item is matched to a known catalogue code
UNCLEAR_STATUSES = ("ambiguous", "not_found")
# rule 2: hold when pending invoices are 3 or more
PENDING_INVOICE_HOLD_AT = 3
# rule 3: hold when the order value is greater than the available credit (equal passes)
CREDIT_HOLD = "order_value > credit_limit - outstanding"
# rule 4: last_payments is "late N/M" with M in 3 or 4; hold when N is 2 or more; unreadable -> hold for review
LAST_PAYMENTS_PATTERN = re.compile(r"^late (\d+)/([34])$")
LATE_PAYMENT_HOLD_AT = 2
# rule 7: only accept and partial commit money, so only they need human approval
NEEDS_APPROVAL = {"accept": True, "partial": True, "hold": False, "ask": False, "out_of_stock": False}


def load_catalogue(path: Path = CATALOGUE_CSV) -> dict[str, CatalogueItem]:
    with open(path, encoding="utf-8", newline="") as f:
        return {
            row["item_code"]: CatalogueItem(**{**row, "aliases": row["aliases"].split("|")})
            for row in csv.DictReader(f)
        }


def parse_last_payments(value: str) -> tuple[int, int] | None:
    """'late 2/4' -> (2, 4). Anything else (or N > M) -> None."""
    m = LAST_PAYMENTS_PATTERN.match(value.strip())
    if not m:
        return None
    late, total = int(m.group(1)), int(m.group(2))
    return (late, total) if late <= total else None


def _result(decision: Decision, reason: str, items: list[DecisionItem], value: float | None) -> DecisionResult:
    return DecisionResult(decision=decision, reason=reason, items=items,
                          needs_approval=NEEDS_APPROVAL[decision], order_value=value)


def _identification_problems(items, customer_id, catalogue, customers) -> list[str]:
    """Rule 1 (+ unknown customer, rule 6 step 1)."""
    problems = []
    if not items:
        problems.append("no order items were found")
    for i in items:
        if i.match_status in UNCLEAR_STATUSES:
            label = "ambiguous" if i.match_status == "ambiguous" else "not found in the catalogue"
            problems.append(f"an item is {label}")
        elif i.item_code not in catalogue:
            problems.append(f"item code {i.item_code} is not in the catalogue")
    if customer_id is None or customer_id not in customers:
        problems.append("the customer could not be identified")
    return problems


def order_value(items: list[DecisionItem], catalogue: dict[str, CatalogueItem]) -> float:
    """Rule 3: sum(quantity * catalogue price), on the requested quantities."""
    return sum(i.qty * catalogue[i.item_code].price for i in items)


def _customer_holds(c: Customer, value: float) -> list[str]:
    """Rules 2, 3, 4. Returns one reason per triggered rule."""
    reasons = []
    if c.pending_invoices >= PENDING_INVOICE_HOLD_AT:  # rule 2
        reasons.append(f"{c.customer_id} has {c.pending_invoices} pending invoices "
                       f"(hold at {PENDING_INVOICE_HOLD_AT} or more)")
    available = c.credit_limit - c.outstanding
    if value > available:  # rule 3
        reasons.append(f"order value {value:g} is more than {c.customer_id}'s available credit {available:g} "
                       f"(limit {c.credit_limit:g} - outstanding {c.outstanding:g})")
    parsed = parse_last_payments(c.last_payments)
    if parsed is None:  # rule 4: missing or unclear history is flagged, never assumed good
        reasons.append(f"{c.customer_id} payment history unreadable ({c.last_payments!r})")
    elif parsed[0] >= LATE_PAYMENT_HOLD_AT:  # rule 4
        reasons.append(f"{c.customer_id} was late on {parsed[0]} of the last {parsed[1]} payments "
                       f"(hold at {LATE_PAYMENT_HOLD_AT} or more)")
    return reasons


def _stock_lines(items: list[DecisionItem], catalogue: dict[str, CatalogueItem]) -> list[str]:
    """Rule 5: one line per item that cannot be fully supplied."""
    lines = []
    for i in items:
        stock = catalogue[i.item_code].stock
        if i.qty > stock:
            lines.append(f"{i.item_code}: {i.qty:g} requested, {stock} in stock, {i.qty - stock:g} unavailable")
    return lines


def decide(items: list[DecisionItem], customer_id: str | None,
           catalogue: dict[str, CatalogueItem], customers: dict[str, Customer]) -> DecisionResult:
    """Rule 6 priority: ask -> hold -> out_of_stock -> partial -> accept.

    Items are returned unchanged with the REQUESTED qty (c05.json convention); the reason says what is short.
    """
    items = list(items)
    problems = _identification_problems(items, customer_id, catalogue, customers)
    if problems:
        return _result("ask", "Need clarification: " + "; ".join(problems) + ".", items, None)

    value = order_value(items, catalogue)
    holds = _customer_holds(customers[customer_id], value)
    if holds:
        return _result("hold", "On hold for review: " + "; ".join(holds) + ".", items, value)

    if all(catalogue[i.item_code].stock == 0 for i in items):
        return _result("out_of_stock", "Out of stock: every requested item has 0 stock.", items, value)

    short = _stock_lines(items, catalogue)
    if short:
        return _result("partial", "Partial stock: " + "; ".join(short) + ".", items, value)

    return _result("accept", f"All {len(items)} item(s) in stock; order value {value:g} is within "
                             f"{customer_id}'s available credit; no pending-invoice or payment-history hold.",
                   items, value)
