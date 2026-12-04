"""Offline tests for agent/match.py. The SIE client is a MOCK (no network): embeddings are character-trigram
hash vectors, reranker scores come from a fixed table. resolve() is tested directly with fixed scores."""
import hashlib

import numpy as np
import pytest
from sie_sdk import RequestError

from agent import match as match_mod
from agent.decide import load_catalogue
from agent.match import MatchError, build_index, match_items, normalise, pack_numbers, resolve, tokens
from agent.schema import CatalogueItem, ExtractedItem


def trigram_vec(text: str, dim: int = 256) -> list[float]:
    v = np.zeros(dim)
    t = f"  {text.lower()}  "
    for i in range(len(t) - 2):
        v[int(hashlib.md5(t[i:i + 3].encode()).hexdigest(), 16) % dim] += 1
    return v.tolist()


class MockSIE:
    """MOCK SIE client. scores: {(query, item_code): score}; default 0.01. error: raised by every call."""

    def __init__(self, scores=None, error=None):
        self.scores = scores or {}
        self.error = error
        self.encode_calls = []
        self.score_calls = []

    def encode(self, model, items, is_query=None, **kwargs):
        self.encode_calls.append((model, [i["text"] for i in items], is_query))
        if self.error:
            raise self.error
        return [{"dense": trigram_vec(i["text"])} for i in items]

    def score(self, model, query, items, **kwargs):
        self.score_calls.append((model, query["text"], [i["id"] for i in items]))
        if self.error:
            raise self.error
        ranked = sorted(((i["id"], self.scores.get((query["text"], i["id"]), 0.01)) for i in items),
                        key=lambda x: -x[1])
        return {"scores": [{"item_id": code, "score": s, "rank": r} for r, (code, s) in enumerate(ranked)]}

    def close(self):
        pass


def cat_item(code, en, hi, aliases, price=10, stock=10):
    return CatalogueItem(item_code=code, name_en=en, name_hi=hi, aliases=aliases, price=price, stock=stock)


SMALL = {
    "MAG-12": cat_item("MAG-12", "Maggi Noodles 12-pack box", "मैगी नूडल्स 12 पैक बॉक्स", ["Maggi 12 wala box", "मैगी बारह वाला बॉक्स"]),
    "MAG-04": cat_item("MAG-04", "Maggi Noodles 4-pack", "मैगी नूडल्स 4 पैक", ["Maggi 4 wala", "मैगी चार वाला"]),
    "ATW-05": cat_item("ATW-05", "Aashirvaad Atta 5kg", "आशीर्वाद आटा 5 किलो", ["आशीर्वाद आटा पांच किलो"]),
    "PAT-05": cat_item("PAT-05", "Pillsbury Atta 5kg", "पिल्सबरी आटा 5 किलो", ["Pillsbury 5 kilo"]),
    "TAT-01": cat_item("TAT-01", "Tata Salt 1kg", "टाटा नमक 1 किलो", ["Tata namak"]),
}


@pytest.fixture(scope="module")
def real_index():
    return build_index(load_catalogue())


@pytest.fixture(autouse=True)
def fresh_doc_cache():
    match_mod._DOC_VECTORS.clear()
    yield
    match_mod._DOC_VECTORS.clear()


def run(texts, client, catalogue=SMALL, **kw):
    return match_items([ExtractedItem(raw_text=t, qty=1) for t in texts], client=client, catalogue=catalogue, **kw)


def scored(*rows):
    """(code, rerank score, cosine) rows, best reranker first."""
    return sorted(rows, key=lambda r: -r[1])


# --- normalise and pack numbers ------------------------------------------------------

def test_normalise_strips_case_spaces_punctuation():
    assert normalise("  Parle-G  Biscuits, 100g ") == normalise("parleg biscuits 100G")


def test_normalise_unifies_chandrabindu_anusvara_and_nukta():
    assert normalise("पाँच") == normalise("पांच")
    assert normalise("ताज़ा") == normalise("ताजा")
    assert normalise("ड़") == normalise("ड")


def test_tokens_split_digits_from_letters():
    assert tokens("12wala") == ["12", "wala"]
    assert tokens("Parle-G 250g") == ["parle", "g", "250", "g"]


@pytest.mark.parametrize("text, expected", [
    ("मैंगी बारावाला बॉक्स", {12}),
    ("मैगी बारह वाला बॉक्स", {12}),
    ("Maggi bara wala", {12}),
    ("Maggi 12wala", {12}),
    ("Maggi barah wala", {12}),
    ("आटा पाँच किलो", {5}),
    ("आटा पांच किलो", {5}),
    ("atta 5 kg", {5}),
    ("Parle-G 250g", {250}),
    ("आटा ५ किलो", {5}),
    ("Tata salt one kilo", {1}),
    ("रेड लेबल ढाई सौ ग्राम", {250}),
    ("पांच सौ ग्राम", {500}),
    ("Maggi masala", set()),
])
def test_pack_numbers(text, expected):
    assert pack_numbers(text) == expected


def test_qty_next_to_count_unit_is_removed():
    assert pack_numbers("2 box Maggi 12 wala", qty=2) == {12}
    assert pack_numbers("मैगी बारह वाला बॉक्स दो", qty=2) == {12}


def test_qty_not_removed_when_unsure():
    assert pack_numbers("Maggi 12 wala", qty=12) == {12}          # no count unit next to it
    assert pack_numbers("2 box Maggi 12 wala", qty=3) == {2, 12}   # number is not the qty


def test_catalogue_item_numbers(real_index):
    assert real_index.item_numbers["MAG-12"] == {12}
    assert real_index.item_numbers["RED-250"] == {250}
    assert real_index.item_numbers["TAT-01"] == {1}


# --- step 1: exact (no SIE) ------------------------------------------------------------

def test_exact_alias_hit_needs_no_sie():
    client = MockSIE(error=RequestError("SIE down"))
    [r] = run(["Maggi 12 wala box"], client)
    assert (r.match_status, r.item_code, r.match_confidence, r.decided_by) == ("matched", "MAG-12", 1.0, "exact")
    assert [c.item_code for c in r.candidates] == ["MAG-12"]
    assert client.encode_calls == [] and client.score_calls == []


def test_exact_hit_without_api_key(monkeypatch):
    monkeypatch.delenv("SIE_API_KEY", raising=False)
    [r] = match_items([ExtractedItem(raw_text="Tata namak", qty=1)], catalogue=SMALL)
    assert r.item_code == "TAT-01"


def test_devanagari_variant_exact_hit():
    [r] = run(["आशीर्वाद आटा पाँच किलो"], MockSIE(error=RequestError("SIE down")))
    assert (r.match_status, r.item_code) == ("matched", "ATW-05")


def test_generic_text_hitting_two_items_is_ambiguous():
    cat = {**SMALL,
           "ATW-05": SMALL["ATW-05"].model_copy(update={"aliases": ["आटा 5 किलो"]}),
           "PAT-05": SMALL["PAT-05"].model_copy(update={"aliases": ["आटा 5 किलो"]})}
    [r] = run(["आटा 5 किलो"], MockSIE(error=RequestError("SIE down")), catalogue=cat)
    assert r.match_status == "ambiguous" and r.item_code is None
    assert {c.item_code for c in r.candidates} == {"ATW-05", "PAT-05"}


def test_real_catalogue_has_no_shared_exact_names(real_index):
    assert all(len(codes) == 1 for codes in real_index.exact.values())


# --- steps after the reranker (resolve, fixed scores, real catalogue) -----------------

def test_pack_filter_picks_mag12_over_tied_mag04(real_index):
    r = resolve("मैंगी बारावाला बॉक्स", scored(("MAG-12", 1.0, 0.6), ("MAG-04", 0.993, 0.6), ("MAG-70", 0.81, 0.5)),
                real_index)
    assert (r.match_status, r.item_code, r.decided_by) == ("matched", "MAG-12", "pack")
    assert [c.item_code for c in r.candidates] == ["MAG-12"]


def test_pack_filter_picks_col250_over_tied_col750(real_index):
    r = resolve("Coke 250 ml bottle", scored(("COL-750", 1.0, 0.6), ("COL-250", 1.0, 0.6), ("PEP-250", 0.9, 0.5)),
                real_index)
    assert (r.match_status, r.item_code) == ("matched", "COL-250")


def test_pack_filter_never_empties_the_list(real_index):
    r = resolve("Maggi 99 wala", scored(("MAG-12", 1.0, 0.6), ("MAG-04", 1.0, 0.6)), real_index)
    assert r.match_status == "ambiguous"
    assert {c.item_code for c in r.candidates} == {"MAG-12", "MAG-04"}


def test_lexical_picks_tata_namak_over_tata_dal(real_index):
    r = resolve("Tata namak ek kilo", scored(("TAT-01", 1.0, 0.7), ("DAL-01", 0.999, 0.7), ("AAN-01", 0.96, 0.6)),
                real_index)
    assert (r.match_status, r.item_code, r.decided_by) == ("matched", "TAT-01", "lexical")


def test_lexical_picks_tata_dal_over_tata_namak(real_index):
    r = resolve("Tata toor dal 1 kilo", scored(("DAL-01", 1.0, 0.7), ("TAT-01", 0.999, 0.7)), real_index)
    assert (r.match_status, r.item_code) == ("matched", "DAL-01")


def test_generic_atta_stays_ambiguous_and_never_offers_10kg(real_index):
    r = resolve("आटा 5 किलो", scored(("ATW-05", 1.0, 0.70), ("PAT-05", 1.0, 0.60), ("FOR-10", 0.999, 0.65)),
                real_index, cos_gap=0.03)
    assert r.match_status == "ambiguous" and r.item_code is None
    assert {c.item_code for c in r.candidates} == {"ATW-05", "PAT-05"}  # cosine gap 0.10 must not pick a brand


def test_small_reranker_gap_without_other_signal_is_ambiguous(real_index):
    r = resolve("Maggi noodles", scored(("MAG-12", 1.0, 0.6), ("MAG-04", 0.99, 0.6)), real_index)
    assert r.match_status == "ambiguous"


def test_cosine_breaks_a_partial_lexical_tie(real_index):
    rows = (("ATW-05", 1.0, 0.80), ("PAT-05", 1.0, 0.70))
    r = resolve("atta 5 kilo xyzbrand", scored(*rows), real_index, cos_gap=0.03)  # 'xyzbrand' in neither item
    assert (r.match_status, r.item_code, r.decided_by) == ("matched", "ATW-05", "cosine")
    r = resolve("atta 5 kilo xyzbrand", scored(("ATW-05", 1.0, 0.71), ("PAT-05", 1.0, 0.70)), real_index, cos_gap=0.03)
    assert r.match_status == "ambiguous"  # cosine margin 0.01 < COS_GAP


def test_single_plausible_with_small_gap_is_ambiguous(real_index):
    r = resolve("Maggi noodles", scored(("MAG-12", 0.86, 0.6), ("MAG-04", 0.84, 0.6)), real_index,
                top_min=0.85, gap_min=0.05)
    assert r.match_status == "ambiguous"


def test_clear_reranker_winner_matches(real_index):
    r = resolve("Surf Excel aadha kilo", scored(("SUR-500", 1.0, 0.7), ("TID-500", 0.158, 0.5)), real_index)
    assert (r.match_status, r.item_code, r.decided_by) == ("matched", "SUR-500", "rerank")


def test_low_score_is_not_found_with_top3(real_index):
    r = resolve("Colgate paste", scored(("COL-250", 0.116, 0.3), ("BRI-100", 0.001, 0.2), ("MAG-70", 0.001, 0.2),
                                        ("MAG-04", 0.001, 0.2)), real_index)
    assert r.match_status == "not_found" and r.item_code is None and len(r.candidates) == 3


def test_thresholds_can_be_overridden(real_index):
    rows = scored(("SUR-500", 1.0, 0.7), ("TID-500", 0.158, 0.5))
    assert resolve("Surf Excel aadha kilo", rows, real_index, gap_min=0.9).match_status == "ambiguous"


# --- SIE path (MOCK client) -------------------------------------------------------------

def test_pack_size_query_reaches_reranker_unchanged():
    q = "Maggi barah wala packet"
    client = MockSIE({(q, "MAG-12"): 1.0, (q, "MAG-04"): 1.0})
    [r] = match_items([ExtractedItem(raw_text=q, qty=7, unit="box")], client=client, catalogue=SMALL)
    assert (r.match_status, r.item_code) == ("matched", "MAG-12")
    assert client.score_calls[0][1] == q  # raw_text unchanged, no qty or unit added
    assert q in client.encode_calls[-1][1]


def test_top5_distinct_items_sent_to_reranker():
    client = MockSIE()
    run(["Maggi"], client, catalogue=load_catalogue())
    sent = client.score_calls[0][2]
    assert len(sent) == 5 and len(set(sent)) == 5


def test_catalogue_embedded_once_per_process():
    client = MockSIE()
    run(["Maggi"], client)
    run(["Tata"], client)
    assert len([c for c in client.encode_calls if c[2] is False]) == 1


def test_sie_error_raises_match_error():
    with pytest.raises(MatchError, match="RequestError"):
        run(["Maggi"], MockSIE(error=RequestError("model not found")))


def test_mixed_exact_and_sie_items_keep_order():
    client = MockSIE({("Maggi barah", "MAG-12"): 1.0})
    results = run(["Tata namak", "Maggi barah"], client)
    assert [r.item_code for r in results] == ["TAT-01", "MAG-12"]
    assert client.score_calls[0][1] == "Maggi barah"  # only the non-exact item went to SIE


def test_empty_input_makes_no_calls():
    client = MockSIE()
    assert match_items([], client=client, catalogue=SMALL) == []
    assert client.encode_calls == []
