"""Step 3: match raw item text to a catalogue item_code with a confidence.

1. Exact match on normalised names/aliases (no SIE call).
2. BAAI/bge-m3 embeddings: top 5 distinct items by best-document cosine; Qwen/Qwen3-Reranker-0.6B reranks them.
3. Deterministic checks after the reranker, because the reranker scores same-brand look-alikes 0.99-1.0
   (it separates brands, not pack sizes):
   plausible (score >= TOP_MIN) -> pack-size filter -> reranker gap -> lexical tie-break -> cosine tie-break.
   Anything still tied is ambiguous. When in doubt: ambiguous, never a guessed match.
In-memory numpy only, no vector database.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
from sie_sdk import Item, SIEClient, SIEError

from agent.config import COS_GAP, GAP_MIN, LEX_GAP, TOP_MIN, make_client
from agent.decide import load_catalogue
from agent.schema import CatalogueItem, ExtractedItem, MatchCandidate, MatchResult
from agent.sie_utils import cached_text, with_retry

EMBED_MODEL = "BAAI/bge-m3"
RERANK_MODEL = "Qwen/Qwen3-Reranker-0.6B"
SHORTLIST = 5   # distinct items sent to the reranker
CANDIDATES = 3  # max candidates returned per item
EMBED_BATCH = 64

NUKTA, CHANDRABINDU, ANUSVARA = "़", "ँ", "ं"
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Number words (keys go through _token_norm, so पाँच and पांच are the same key).
NUMBER_WORDS = {
    # Hindi
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाच": 5, "छह": 6, "छः": 6, "छे": 6, "सात": 7, "आठ": 8,
    "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "बारा": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15,
    "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "बीस": 20, "पच्चीस": 25, "तीस": 30, "पचास": 50,
    "सौ": 100, "हजार": 1000, "ढाई": 2.5,
    # Hinglish (Roman)
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "paach": 5, "chhe": 6, "chhah": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "bara": 12, "baara": 12, "baarah": 12,
    "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18, "unnis": 19, "bees": 20,
    "pachis": 25, "pachchis": 25, "tees": 30, "pachas": 50, "sau": 100, "hazar": 1000, "hazaar": 1000, "dhai": 2.5,
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "fifty": 50, "hundred": 100,
}
MULTIPLIERS = {100: ("सौ", "sau", "hundred"), 1000: ("हजार", "hazar", "hazaar")}
NUMBER_SUFFIXES = ("वाला", "वाले", "वाली", "wala", "wale", "wali")
# Units that count packs; a number equal to qty right next to one of these is the order quantity, not a pack size.
COUNT_UNITS = {"box", "boxes", "carton", "cartons", "packet", "packets", "bag", "bags", "pouch", "pouches",
               "bottle", "bottles", "tin", "tins", "piece", "pieces", "pcs", "बॉक्स", "डिब्बा", "डिब्बे", "पैकेट",
               "कार्टन", "बोरी", "थैला", "थैले", "बोतल"}
# Pack-size units are not brand/product words, so the lexical step ignores them.
UNIT_TOKENS = {"kg", "kilo", "kgs", "g", "gm", "gram", "grams", "ml", "l", "litre", "liter", "ltr",
               "किलो", "ग्राम", "मिली", "मिलीलीटर", "लीटर"}
# Generic words; ignored by the lexical step only if no catalogue document contains them.
STOP_TOKENS = {"wala", "wale", "wali", "वाला", "वाले", "वाली", "box", "pack", "packet", "bada", "badi", "chhota",
               "chhoti", "बडा", "बडी", "छोटा", "छोटी", "बॉक्स", "पैक", "पैकेट", "ka", "ki", "ke", "का", "की", "के",
               "of", "the", "and", "aur", "और", "carton", "bag", "tin"}

# Document embeddings per catalogue, computed once per process (key = hash of the document texts).
_DOC_VECTORS: dict[str, np.ndarray] = {}


class MatchError(RuntimeError):
    """SIE embedding or reranking failed after the retry."""


# --- text normalisation ------------------------------------------------------------

def _token_norm(text: str) -> str:
    """Lowercase, chandrabindu -> anusvara, nukta dropped (NFD splits precomposed nukta letters)."""
    s = unicodedata.normalize("NFD", text.lower()).replace(NUKTA, "").replace(CHANDRABINDU, ANUSVARA)
    return unicodedata.normalize("NFC", s)


def normalise(text: str) -> str:
    """Exact-match key: _token_norm, then drop spaces, punctuation and symbols."""
    return "".join(ch for ch in _token_norm(text) if unicodedata.category(ch)[0] not in "PZS")


def tokens(text: str) -> list[str]:
    """Normalised tokens; Devanagari digits -> Latin; digits split from letters ('12wala' -> '12', 'wala')."""
    s = _token_norm(text).translate(DEVANAGARI_DIGITS)
    s = re.sub(r"(?<=\d)(?=[^\d\s.])|(?<=[^\d\s.])(?=\d)", " ", s)
    s = "".join(" " if unicodedata.category(ch)[0] in "PZS" and ch != "." else ch for ch in s)
    return [t.strip(".") for t in s.split() if t.strip(".")]


def _token_number(tok: str) -> float | None:
    """Number value of one token ('12', 'बारह', 'बारावाला', 'bara'), else None."""
    for suffix in NUMBER_SUFFIXES:
        if tok.endswith(suffix) and tok != suffix:
            tok = tok[: -len(suffix)]
            break
    if re.fullmatch(r"\d+(\.\d+)?", tok):
        return float(tok)
    return NUMBER_WORDS.get(tok)


def _numbers_with_positions(toks: list[str]) -> list[tuple[int, float]]:
    """(token index, value); 'पांच सौ' -> 500, 'ढाई सौ' -> 250."""
    out: list[tuple[int, float]] = []
    for i, tok in enumerate(toks):
        value = _token_number(tok)
        if value is None:
            continue
        multiplier = next((m for m, words in MULTIPLIERS.items() if tok in words), None)
        if multiplier and out and out[-1][0] == i - 1 and out[-1][1] < multiplier:
            out[-1] = (out[-1][0], out[-1][1] * multiplier)
        else:
            out.append((i, value))
    return [(i, v) for i, v in out if v != 2.5]  # bare 'ढाई' without 'सौ' is not a pack number


def pack_numbers(text: str, qty: float | None = None) -> set[float]:
    """Pack-size numbers in text. A number equal to qty right next to a count unit ('2 box', 'बॉक्स दो') is
    the order quantity and is removed (one occurrence); nothing else is removed."""
    toks = tokens(text)
    found = _numbers_with_positions(toks)
    if qty is not None:
        for k, (i, value) in enumerate(found):
            neighbours = toks[max(i - 1, 0):i] + toks[i + 1:i + 2]
            if value == qty and any(n in COUNT_UNITS for n in neighbours):
                del found[k]
                break
    return {v for _, v in found}


# --- catalogue index ----------------------------------------------------------------

@dataclass
class CatalogueIndex:
    catalogue: dict[str, CatalogueItem]
    docs: list[str] = field(default_factory=list)        # one per name_en, name_hi, alias
    doc_codes: list[str] = field(default_factory=list)   # docs[i] belongs to doc_codes[i]
    exact: dict[str, set[str]] = field(default_factory=dict)        # normalised doc -> item codes
    rerank_text: dict[str, str] = field(default_factory=dict)       # item code -> all its names
    item_numbers: dict[str, set[float]] = field(default_factory=dict)  # item code -> pack numbers in its names
    item_tokens: dict[str, set[str]] = field(default_factory=dict)     # item code -> tokens of its names
    vocabulary: set[str] = field(default_factory=set)                  # all catalogue tokens


def build_index(catalogue: dict[str, CatalogueItem]) -> CatalogueIndex:
    index = CatalogueIndex(catalogue=catalogue)
    for code, entry in catalogue.items():
        names = [entry.name_en, entry.name_hi, *entry.aliases]
        index.item_numbers[code] = set()
        index.item_tokens[code] = set()
        for name in names:
            index.docs.append(name)
            index.doc_codes.append(code)
            index.exact.setdefault(normalise(name), set()).add(code)
            index.item_numbers[code] |= pack_numbers(name)
            index.item_tokens[code] |= set(tokens(name))
        index.rerank_text[code] = "; ".join(names)
        index.vocabulary |= index.item_tokens[code]
    return index


def content_tokens(text: str, index: CatalogueIndex) -> list[str]:
    """Brand/product words of the query: no numbers, no units, no stop tokens that no catalogue name uses."""
    return [t for t in tokens(text)
            if _token_number(t) is None and t not in UNIT_TOKENS
            and not (t in STOP_TOKENS and t not in index.vocabulary)]


def lexical_score(content: list[str], code: str, index: CatalogueIndex) -> float:
    """Fraction of the query's content tokens found in the item's names."""
    if not content:
        return 0.0
    return sum(t in index.item_tokens[code] for t in content) / len(content)


# --- SIE calls ----------------------------------------------------------------------

def _sie(fn, what: str):
    try:
        return with_retry(fn)
    except SIEError as err:
        raise MatchError(f"{what} failed: {type(err).__name__}: {err}") from err


def _embed(client: SIEClient, texts: list[str], is_query: bool) -> np.ndarray:
    vectors = []
    for start in range(0, len(texts), EMBED_BATCH):
        batch = [Item(text=t) for t in texts[start:start + EMBED_BATCH]]
        results = _sie(lambda: client.encode(EMBED_MODEL, batch, is_query=is_query), f"{EMBED_MODEL} encode")
        vectors += [np.asarray(r["dense"], dtype=float) for r in results]
    m = np.stack(vectors)
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def _doc_vectors(client: SIEClient, index: CatalogueIndex) -> np.ndarray:
    payload = json.dumps(index.docs, ensure_ascii=False).encode("utf-8")
    key = hashlib.sha256(payload).hexdigest()
    if key not in _DOC_VECTORS:
        raw = cached_text(EMBED_MODEL + ":docs", payload,
                          lambda: json.dumps(_embed(client, index.docs, is_query=False).tolist()))
        _DOC_VECTORS[key] = np.asarray(json.loads(raw), dtype=float)
    return _DOC_VECTORS[key]


def _shortlist(query_vec: np.ndarray, doc_vecs: np.ndarray, index: CatalogueIndex) -> dict[str, float]:
    """Top SHORTLIST distinct item codes -> their best-document cosine."""
    sims = doc_vecs @ query_vec
    best: dict[str, float] = {}
    for i in np.argsort(-sims):
        code = index.doc_codes[i]
        if code not in best:
            best[code] = float(sims[i])
            if len(best) == SHORTLIST:
                break
    return best


def _rerank(client: SIEClient, query: str, codes: list[str], index: CatalogueIndex) -> list[tuple[str, float]]:
    items = [Item(id=code, text=index.rerank_text[code]) for code in codes]
    result = _sie(lambda: client.score(RERANK_MODEL, query=Item(text=query), items=items), f"{RERANK_MODEL} score")
    return sorted(((e["item_id"], float(e["score"])) for e in result["scores"]), key=lambda x: -x[1])


Scored = tuple[str, float, float]  # (item_code, reranker score, best-document cosine)


def score_items(raw_texts: list[str], client: SIEClient, index: CatalogueIndex) -> list[list[Scored]]:
    """Reranked shortlist with cosines, best reranker score first, for each raw text."""
    doc_vecs = _doc_vectors(client, index)
    query_vecs = _embed(client, raw_texts, is_query=True)
    out = []
    for text, q in zip(raw_texts, query_vecs):
        cos = _shortlist(q, doc_vecs, index)
        out.append([(code, score, cos[code]) for code, score in _rerank(client, text, list(cos), index)])
    return out


# --- decision -----------------------------------------------------------------------

def _candidate(code: str, score: float, catalogue: dict[str, CatalogueItem]) -> MatchCandidate:
    e = catalogue[code]
    return MatchCandidate(item_code=code, name_en=e.name_en, name_hi=e.name_hi, score=min(max(score, 0.0), 1.0))


def _result(raw_text, status, code, confidence, cands, decided_by, index) -> MatchResult:
    return MatchResult(raw_text=raw_text, item_code=code, match_confidence=min(max(confidence, 0.0), 1.0),
                       match_status=status, decided_by=decided_by,
                       candidates=[_candidate(c, s, index.catalogue) for c, s in cands[:CANDIDATES]])


def exact_match(raw_text: str, index: CatalogueIndex) -> MatchResult | None:
    """Step 1, no SIE: one item -> matched 1.0; two or more items -> ambiguous between them."""
    codes = sorted(index.exact.get(normalise(raw_text), set()))
    if not codes:
        return None
    if len(codes) == 1:
        return _result(raw_text, "matched", codes[0], 1.0, [(codes[0], 1.0)], "exact", index)
    return _result(raw_text, "ambiguous", None, 1.0, [(c, 1.0) for c in codes], "exact", index)


def resolve(raw_text: str, scored: list[Scored], index: CatalogueIndex, qty: float | None = None,
            top_min: float = TOP_MIN, gap_min: float = GAP_MIN,
            lex_gap: float = LEX_GAP, cos_gap: float = COS_GAP) -> MatchResult:
    """Steps after the reranker. scored is best reranker score first."""
    def won(code: str, step: str) -> MatchResult:
        score = next(s for c, s, _ in scored if c == code)
        return _result(raw_text, "matched", code, score, [(code, score)], step, index)

    def ambiguous(codes: list[str], step: str) -> MatchResult:
        rerank = {c: s for c, s, _ in scored}
        return _result(raw_text, "ambiguous", None, rerank[codes[0]], [(c, rerank[c]) for c in codes], step, index)

    if not scored or scored[0][1] < top_min:
        top = scored[0][1] if scored else 0.0
        return _result(raw_text, "not_found", None, top, [(c, s) for c, s, _ in scored], "not_found", index)

    plausible = [c for c, s, _ in scored if s >= top_min]
    rerank = {c: s for c, s, _ in scored}
    cosine = {c: cs for c, _, cs in scored}

    # pack-size filter: keep items whose names contain all query pack numbers (never filter everything away)
    numbers = pack_numbers(raw_text, qty)
    kept = [c for c in plausible if numbers <= index.item_numbers[c]] if numbers else plausible
    filtered = bool(numbers) and 0 < len(kept) < len(plausible)
    kept = kept or plausible
    if filtered and len(kept) == 1:
        return won(kept[0], "pack")
    # reranker gap: among the pack-size survivors if the filter removed something, else the whole shortlist
    ranked = kept if filtered else [c for c, _, _ in scored]
    second = rerank[ranked[1]] if len(ranked) > 1 else 0.0
    if rerank[ranked[0]] - second >= gap_min:
        return won(ranked[0], "rerank")
    if len(kept) == 1:  # only one plausible item but its gap to a non-plausible one is too small
        return ambiguous([c for c, _, _ in scored[:2]], "ambiguous")

    # lexical tie-break on brand/product words
    content = content_tokens(raw_text, index)
    lex = {c: lexical_score(content, c, index) for c in kept}
    by_lex = sorted(kept, key=lambda c: (-lex[c], -rerank[c]))
    top_two_rerank = [c for c, _, _ in scored[:2]]
    if lex[by_lex[0]] - lex[by_lex[1]] >= lex_gap and by_lex[0] in top_two_rerank:
        return won(by_lex[0], "lexical")
    survivors = [c for c in kept if lex[c] >= lex[by_lex[0]] - lex_gap]  # reranker order kept

    # cosine tie-break, only if the query has words that no survivor explains (a full lexical tie means the
    # query itself does not say which one, e.g. 'आटा 5 किलो' without a brand: that must stay ambiguous)
    if len(survivors) > 1 and content and lex[by_lex[0]] < 1.0:
        by_cos = sorted(survivors, key=lambda c: -cosine[c])
        if cosine[by_cos[0]] - cosine[by_cos[1]] >= cos_gap:
            return won(by_cos[0], "cosine")
    return ambiguous(survivors, "ambiguous")


def match_items(items: list[ExtractedItem], client: SIEClient | None = None,
                catalogue: dict[str, CatalogueItem] | None = None, **thresholds) -> list[MatchResult]:
    """Match each extracted item. Exact hits never call SIE. raw_text goes to SIE unchanged (pack size kept,
    qty never added). thresholds: optional top_min, gap_min, lex_gap, cos_gap overrides."""
    if not items:
        return []
    index = build_index(catalogue if catalogue is not None else load_catalogue())
    results: list[MatchResult | None] = [exact_match(i.raw_text, index) for i in items]
    todo = [k for k, r in enumerate(results) if r is None]
    if todo:
        own_client = client is None
        client = client or make_client()
        try:
            scored = score_items([items[k].raw_text for k in todo], client, index)
        finally:
            if own_client:
                client.close()
        for k, s in zip(todo, scored):
            results[k] = resolve(items[k].raw_text, s, index, items[k].qty, **thresholds)
    return [r for r in results if r is not None]
