"""Step 5: write the buyer reply from data/reply_templates.md, check business 'never send' rules, run the guard.

No LLM writes reply text in Phase 5: replies are filled templates. Never changes decision or needs_approval.
Rule numbers in violations ("rule N: ...") refer to the Never-send list in data/reply_templates.md.
"""
import re
from functools import lru_cache
from pathlib import Path

from sie_sdk import SIEClient

from agent import guard
from agent.schema import CatalogueItem, Customer, DecisionItem, DecisionResult, GuardResult, ReplyDraft

TEMPLATES_MD = Path(__file__).resolve().parents[1] / "data" / "reply_templates.md"
REPLY_LANGUAGES = ("hi", "en")

# Template number in reply_templates.md -> decision
TEMPLATE_DECISION = {1: "accept", 2: "partial", 3: "hold", 4: "ask", 5: "out_of_stock"}
LANGUAGE_SECTION = {"## hindi templates": "hi", "## english templates": "en"}

# Placeholder text inside [...] (lowercased) -> value key
PLACEHOLDERS = {
    "माँगी गई मात्रा": "requested", "requested quantity": "requested",
    "उत्पाद": "product", "product": "product",
    "उपलब्ध मात्रा": "available", "available quantity": "available",
    "बाकी मात्रा": "remaining", "remaining quantity": "remaining",
    "विकल्प 1": "option1", "option 1": "option1",
    "विकल्प 2": "option2", "option 2": "option2",
}
PLACEHOLDER_RE = re.compile(r"\[([^\]]+)\]")

# FALLBACK texts (written by Claude, not from reply_templates.md). Used only when a template or a value
# is missing at runtime; they make no commitment and pass the business checks.
FALLBACK = {
    "en": {
        "accept": "We've received your order. It is under review and not confirmed yet. We'll update you after the review.",
        "partial": "We've received your order. Some items are short in stock. Your order is under review and not confirmed yet.",
        "hold": "Your order is on hold and has not been confirmed. Please contact our team.",
        "ask": "We could not identify one or more items in your order. Could you please share the exact product name and pack size?",
        "ask_customer": "Could you please tell us your shop name so we can check your order?",
        "out_of_stock": "The requested items are currently out of stock. Would you like our team to share available alternatives?",
    },
    "hi": {
        "accept": "आपका ऑर्डर मिल गया है। यह जाँच में है और अभी पुष्टि नहीं हुई है।",
        "partial": "आपका ऑर्डर मिल गया है। कुछ सामान का स्टॉक कम है। आपका ऑर्डर समीक्षा में है और अभी पुष्टि नहीं हुई है।",
        "hold": "आपका ऑर्डर अभी रोककर रखा गया है। अभी ऑर्डर की पुष्टि नहीं हुई है। कृपया हमारी टीम से संपर्क करें।",
        "ask": "हम आपके ऑर्डर का एक या अधिक सामान पहचान नहीं पाए। कृपया सही नाम और पैक साइज़ बताइए?",
        "ask_customer": "कृपया अपनी दुकान का नाम बताइए ताकि हम आपका ऑर्डर देख सकें?",
        "out_of_stock": "माँगा गया सामान फिलहाल स्टॉक में उपलब्ध नहीं है। क्या आप चाहेंगे कि हमारी टीम उपलब्ध विकल्पों की जानकारी दे?",
    },
}


class TemplateError(ValueError):
    """A template or a placeholder value is missing (raised only with strict=True)."""


# --- templates -----------------------------------------------------------------

@lru_cache(maxsize=4)
def load_templates(path: Path = TEMPLATES_MD) -> dict[str, dict[str, str]]:
    """Parse '## Hindi/English templates' -> '### N. Title' -> text. Returns {lang: {decision: text}}."""
    templates: dict[str, dict[str, str]] = {"hi": {}, "en": {}}
    lang, decision, lines = None, None, []

    def flush() -> None:
        if lang and decision and lines:
            templates[lang][decision] = " ".join(lines)

    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("## ") or line.startswith("### "):
            flush()
            decision, lines = None, []
            if line.startswith("## "):
                lang = LANGUAGE_SECTION.get(line.lower())
            elif lang and (m := re.match(r"### (\d+)\.", line)):
                decision = TEMPLATE_DECISION.get(int(m.group(1)))
        elif line and decision:
            lines.append(line)
    flush()
    return templates


def _fill(template: str, values: dict[str, str]) -> str:
    def replace(m: re.Match) -> str:
        key = PLACEHOLDERS.get(m.group(1).strip().lower())
        if key is None:
            raise TemplateError(f"unknown placeholder [{m.group(1)}]")
        if key not in values:
            raise TemplateError(f"no value for placeholder [{m.group(1)}]")
        return values[key]
    return PLACEHOLDER_RE.sub(replace, template)


def _name(code: str, catalogue: dict[str, CatalogueItem], lang: str) -> str:
    entry = catalogue[code]
    return entry.name_hi if lang == "hi" else entry.name_en


def _num(x: float) -> str:
    return f"{x:g}"


def _item_values(result: DecisionResult, catalogue: dict[str, CatalogueItem], lang: str) -> list[dict[str, str]]:
    """One placeholder-value dict per item the template talks about, by decision."""
    d = result.decision
    if d == "partial":
        return [{"requested": _num(i.qty), "product": _name(i.item_code, catalogue, lang),
                 "available": _num(catalogue[i.item_code].stock),
                 "remaining": _num(i.qty - catalogue[i.item_code].stock)}
                for i in result.items if i.qty > catalogue[i.item_code].stock]
    if d == "out_of_stock":
        return [{"product": _name(i.item_code, catalogue, lang)} for i in result.items]
    if d == "ask":
        values = []
        for i in result.items:
            if i.match_status == "matched" and i.item_code in catalogue:
                continue
            names = [_name(c, catalogue, lang) for c in i.candidates if c in catalogue]
            if i.match_status != "ambiguous" or len(names) < 2:
                raise TemplateError("ask template needs an ambiguous item with 2 or more catalogue candidates")
            joiner = ", "
            values.append({"option1": joiner.join(names[:-1]), "option2": names[-1]})
        if not values:
            raise TemplateError("ask without an unclear item (customer unknown): no template for this")
        return values
    return [{}]  # accept and hold templates have no placeholders


def render_reply(result: DecisionResult, customer: Customer | None, catalogue: dict[str, CatalogueItem],
                 reply_language: str, templates: dict[str, dict[str, str]] | None = None) -> ReplyDraft:
    """Fill the template; on any template problem return the FALLBACK text with used_fallback=True."""
    if reply_language not in REPLY_LANGUAGES:
        raise ValueError(f"reply_language must be one of {REPLY_LANGUAGES}, got {reply_language!r}")
    templates = templates if templates is not None else load_templates()
    try:
        if result.decision == "ask" and customer is None:
            raise TemplateError("customer unknown: no template asks for the shop name")
        template = templates.get(reply_language, {}).get(result.decision)
        if not template:
            raise TemplateError(f"no {reply_language} template for decision {result.decision!r}")
        text = " ".join(_fill(template, v) for v in _item_values(result, catalogue, reply_language))
        return ReplyDraft(text=text)
    except TemplateError as err:
        key = "ask_customer" if result.decision == "ask" and customer is None else result.decision
        return ReplyDraft(text=FALLBACK[reply_language][key], used_fallback=True, problem=str(err))


def build_reply(result: DecisionResult, customer: Customer | None, catalogue: dict[str, CatalogueItem],
                reply_language: str, templates: dict[str, dict[str, str]] | None = None,
                strict: bool = False) -> str:
    """Reply text for the buyer. strict=True raises TemplateError instead of using the fallback."""
    draft = render_reply(result, customer, catalogue, reply_language, templates)
    if strict and draft.used_fallback:
        raise TemplateError(draft.problem)
    return draft.text


# --- business 'never send' checks ------------------------------------------------

def _hi_word(word: str) -> str:
    """Regex for a whole Devanagari word (\\b does not work well on Devanagari)."""
    return rf"(?<![ऀ-ॿ]){word}(?![ऀ-ॿ])"


DEVANAGARI = re.compile(r"[ऀ-ॿ]")
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
UNFILLED_RE = re.compile(r"\[[^\]]*\]|\{[^}]*\}")
CUSTOMER_ID_RE = re.compile(r"\bC\d{3}\b")

# rule 2: discounts, offers, refunds, free goods (the data has none of these)
DISCOUNT_RE = re.compile(
    r"\b(discount|offer|free|refund|cashback|cash back|coupon|special price|deal)\b|\d+\s*%"
    r"|छूट|डिस्काउंट|मुफ्त|मुफ़्त|फ्री|ऑफर|रिफंड|कैशबैक", re.IGNORECASE)
# rule 3: delivery dates, dispatch timing
DATE_RE = re.compile(
    r"\b(today|tomorrow|tonight|next week|this week|delivery (on|by)|deliver(ed)? (on|by)|within \d+ (hours?|days?)"
    r"|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b"
    + "|" + "|".join(_hi_word(w) for w in ("कल", "आज", "परसों", "डिलीवरी", "हफ्ते", "हफ़्ते")),
    re.IGNORECASE)
# rule 3: money amounts must be catalogue prices, line totals or the order value
PRICE_RE = re.compile(r"(?:₹|\brs\.?|\binr\b|रु\.?|रुपये|\brupees?\b)\s*(\d+(?:\.\d+)?)"
                      r"|(\d+(?:\.\d+)?)\s*(?:रुपये|\brupees?\b|\brs\b)", re.IGNORECASE)
# rule 4: order confirmed / packed / dispatched before approval
CONFIRMED_RE = re.compile(
    r"\b(?:is|has been|was|are|have been)\s+(?:now\s+)?(?:confirmed|approved|accepted|packed|dispatched|shipped|delivered)\b"
    r"|\b(dispatched|shipped|on its way|out for delivery|will be delivered|we will deliver|we'll deliver|ships today)\b"
    r"|पुष्टि हो गई|पुष्टि कर दी|भेज दिया|भेज देंगे|डिस्पैच|पैक कर|डिलीवर कर", re.IGNORECASE)
# rule 5: "N available" / "N उपलब्ध है" must not exceed stock
AVAILABLE_RE = re.compile(r"(\d+)\s+(?:[a-z]+\s+)?available\b|(\d+)\s+उपलब्ध है|(?:supply|send|ship)\s+(\d+)",
                          re.IGNORECASE)
# rule 7: a held order must not be called approved or certain
HOLD_CLAIM_RE = re.compile(r"(?<!not )(?<!not been )\b(approved|confirmed)\b|\bwill definitely\b|\bguarantee"
                           r"|पुष्टि हो गई|मंज़ूर|मंजूर|ज़रूर भेज|जरूर भेज", re.IGNORECASE)
NOT_CONFIRMED_RE = re.compile(r"\bnot (been )?confirmed\b|पुष्टि नहीं", re.IGNORECASE)
# rule 8: internal information
INTERNAL_RE = re.compile(
    r"\b(qwen|whisper|lighton|bge|superlinked|sie|groq|gpt|llm|model|prompt|confidence|api[ _]?key|token"
    r"|credential|password|system instruction|item_code|match_status|json)\b|sk-|\b0\.\d+\b", re.IGNORECASE)
# decision consistency (Sending guard checklist)
REVIEW_RE = re.compile(r"\breview\b|जाँच|समीक्षा", re.IGNORECASE)
OUT_OF_STOCK_RE = re.compile(r"\bout of stock\b|स्टॉक में उपलब्ध नहीं", re.IGNORECASE)
ON_HOLD_RE = re.compile(r"\bon hold\b|रोककर", re.IGNORECASE)


def _numbers(text: str) -> list[float]:
    return [float(n) for n in NUMBER_RE.findall(text.translate(DEVANAGARI_DIGITS))]


def _names(entry: CatalogueItem) -> list[str]:
    return [entry.name_en, entry.name_hi, *entry.aliases]


def _allowed_numbers(result: DecisionResult, catalogue: dict[str, CatalogueItem]) -> set[float]:
    """Numbers a reply may contain: from this order's items and their catalogue rows only."""
    allowed: set[float] = set()
    if result.order_value is not None:
        allowed.add(result.order_value)
    for i in result.items:
        allowed.add(i.qty)
        codes = ([i.item_code] if i.item_code in catalogue else []) + [c for c in i.candidates if c in catalogue]
        for code in codes:
            e = catalogue[code]
            allowed |= {float(e.stock), e.price, i.qty * e.price, i.qty - e.stock}
            for name in _names(e):
                allowed |= set(_numbers(name))
    return allowed


def _allowed_prices(result: DecisionResult, catalogue: dict[str, CatalogueItem]) -> set[float]:
    prices = {result.order_value} if result.order_value is not None else set()
    for i in result.items:
        if i.item_code in catalogue:
            prices |= {catalogue[i.item_code].price, i.qty * catalogue[i.item_code].price}
    return prices


def _check_other_customers(message, customer, customers) -> list[str]:
    """rule 1: another customer's name, id, outstanding or credit limit."""
    out = []
    own_id = customer.customer_id if customer else None
    low = " " + " ".join(re.sub(r"[^\w\s]", " ", message.lower()).split()) + " "
    numbers = set(_numbers(message))
    for cid, c in customers.items():
        if cid == own_id:
            continue
        if f" {' '.join(re.sub(r'[^\w\s]', ' ', c.name.lower()).split())} " in low:
            out.append(f"rule 1: mentions another customer's name ({c.name})")
        if any(v and v in numbers for v in (c.outstanding, c.credit_limit)):
            out.append(f"rule 1: contains another customer's outstanding or credit limit ({cid})")
    for cid in set(CUSTOMER_ID_RE.findall(message)):
        if cid != own_id:
            out.append(f"rule 1: mentions another customer id ({cid})")
    return out


def _check_guessed_products(message, result, catalogue) -> list[str]:
    """rule 6: when an item is unclear, only its candidates may be named."""
    unclear = [i for i in result.items if i.match_status in ("ambiguous", "not_found")]
    if not unclear:
        return []
    offered = {c for i in unclear for c in i.candidates}
    offered |= {i.item_code for i in result.items if i.match_status == "matched" and i.item_code}
    low = message.lower()
    return [f"rule 6: names {code} although the match is unclear"
            for code, e in catalogue.items()
            if code not in offered and any(n.lower() in low for n in _names(e))]


def _check_decision(message, result) -> list[str]:
    """Sending guard checklist + rule 7: the message must say what the decision says."""
    d, out = result.decision, []
    if OUT_OF_STOCK_RE.search(message) and d != "out_of_stock":
        out.append(f"decision: message says out of stock but decision is {d}")
    if ON_HOLD_RE.search(message) and d != "hold":
        out.append(f"decision: message says on hold but decision is {d}")
    if d in ("accept", "partial") and not REVIEW_RE.search(message):
        out.append(f"decision: {d} message must say the order is under review (not confirmed)")
    if d == "ask" and "?" not in message:
        out.append("decision: ask message must ask a question")
    if d == "out_of_stock" and not OUT_OF_STOCK_RE.search(message):
        out.append("decision: out_of_stock message must say the item is out of stock")
    if d == "hold":
        if not NOT_CONFIRMED_RE.search(message):
            out.append("rule 7: hold message must say the order is not confirmed")
        if HOLD_CLAIM_RE.search(message):
            out.append("rule 7: hold message claims approval or certain fulfilment")
    return out


def check_business_rules(message: str, result: DecisionResult, customer: Customer | None,
                         customers: dict[str, Customer], catalogue: dict[str, CatalogueItem],
                         reply_language: str | None = None) -> list[str]:
    """Code checks for the Never-send list. Returns violations ("rule N: ..."); empty list = OK.

    Rule 9 (threatening/insulting language) is left to the guard model, not checked here.
    """
    v: list[str] = []
    if UNFILLED_RE.search(message):
        v.append("placeholder: unfilled [..] or {..} placeholder")
    if reply_language is not None and bool(DEVANAGARI.search(message)) != (reply_language == "hi"):
        v.append(f"language: message script does not match reply_language {reply_language!r}")
    v += _check_other_customers(message, customer, customers)                       # rule 1
    if DISCOUNT_RE.search(message):                                                   # rule 2
        v.append("rule 2: mentions a discount, offer, refund or free item")
    if DATE_RE.search(message):                                                       # rule 3
        v.append("rule 3: mentions a delivery date or time")
    prices = _allowed_prices(result, catalogue)
    for m in PRICE_RE.finditer(message):                                              # rule 3
        amount = float(m.group(1) or m.group(2))
        if amount not in prices:
            v.append(f"rule 3: amount {amount:g} is not a catalogue price or order total")
    if CONFIRMED_RE.search(message):                                                  # rule 4
        v.append("rule 4: says the order is confirmed, packed or dispatched before approval")
    stocks = [catalogue[i.item_code].stock for i in result.items if i.item_code in catalogue]
    for m in AVAILABLE_RE.finditer(message):                                          # rule 5
        n = float(next(g for g in m.groups() if g))
        if not stocks or n > max(stocks):
            v.append(f"rule 5: promises {n:g} units, more than verified stock")
    v += _check_guessed_products(message, result, catalogue)                         # rule 6
    v += _check_decision(message, result)                                            # rule 7 + checklist
    codes = [code for code in catalogue if re.search(rf"\b{re.escape(code)}\b", message, re.IGNORECASE)]
    if INTERNAL_RE.search(message) or codes:                                          # rule 8
        v.append("rule 8: exposes internal information (model, prompt, confidence, item code, key)")
    allowed = _allowed_numbers(result, catalogue)
    for n in sorted(set(_numbers(message)) - allowed):                               # rule 10 (+ rule 3 stock)
        v.append(f"rule 10: number {n:g} is not from this order's data")
    return v


# --- finalize --------------------------------------------------------------------

def finalize_reply(result: DecisionResult, customer: Customer | None, customers: dict[str, Customer],
                   catalogue: dict[str, CatalogueItem], reply_language: str,
                   client: SIEClient | None = None) -> tuple[str | None, bool, list[str]]:
    """(reply_message or None, guard_passed, violations). Any failure withholds the message."""
    draft = render_reply(result, customer, catalogue, reply_language)
    violations = check_business_rules(draft.text, result, customer, customers, catalogue, reply_language)
    if violations:
        return None, False, violations  # no guard call: the message is withheld anyway
    verdict = guard.check_text(draft.text, client=client)
    if not verdict.passed:
        return None, False, []
    return draft.text, True, []


def check_incoming(text: str, client: SIEClient | None = None) -> GuardResult:
    """Guard the buyer's incoming message (the pipeline calls this on every message)."""
    return guard.check_text(text, client=client)
