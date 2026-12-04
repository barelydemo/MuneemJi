"""Find which customer sent an order: explicit customer ID first, then shop name (exact, then fuzzy)."""
import csv
import re
from difflib import SequenceMatcher
from pathlib import Path

from agent.schema import Customer

CUSTOMERS_CSV = Path(__file__).resolve().parents[1] / "data" / "customers.csv"

ID_PATTERN = re.compile(r"\bC\d{3}\b")  # customer IDs look like C001
FUZZY_MIN_RATIO = 0.85


def load_customers(path: Path = CUSTOMERS_CSV) -> dict[str, Customer]:
    with open(path, encoding="utf-8", newline="") as f:
        return {row["customer_id"]: Customer(**row) for row in csv.DictReader(f)}


def _normalise(text: str) -> str:
    """Lowercase, punctuation to spaces, single spaces."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def _by_id(text: str, customers: dict[str, Customer]) -> tuple[bool, str | None]:
    """(found_any_id, customer_id). Several different IDs or an unknown ID give None."""
    ids = set(ID_PATTERN.findall(text))
    if not ids:
        return False, None
    if len(ids) == 1 and (only := ids.pop()) in customers:
        return True, only
    return True, None


def _by_exact_name(norm_text: str, customers: dict[str, Customer]) -> list[str]:
    padded = f" {norm_text} "
    return [cid for cid, c in customers.items() if f" {_normalise(c.name)} " in padded]


def _best_window_ratio(name: str, words: list[str]) -> float:
    """Best similarity between the name and any run of text words of about the same length."""
    n = len(name.split())
    best = 0.0
    for size in (n - 1, n, n + 1):
        if size < 1:
            continue
        for start in range(len(words) - size + 1):
            window = " ".join(words[start:start + size])
            best = max(best, SequenceMatcher(None, name, window).ratio())
    return best


def _by_fuzzy_name(norm_text: str, customers: dict[str, Customer]) -> list[str]:
    words = norm_text.split()
    return [cid for cid, c in customers.items()
            if _best_window_ratio(_normalise(c.name), words) >= FUZZY_MIN_RATIO]


def resolve_customer(text: str, customers: dict[str, Customer] | None = None) -> str | None:
    """Return the one customer_id the text points to, or None if unknown or not unique (never guess)."""
    customers = customers if customers is not None else load_customers()
    found_id, cid = _by_id(text, customers)
    if found_id:
        return cid
    norm = _normalise(text)
    for matcher in (_by_exact_name, _by_fuzzy_name):
        hits = matcher(norm, customers)
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return None  # two shops fit equally well: ask instead of guessing
    return None
