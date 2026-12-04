"""Single source of truth for the data formats. Must match docs/CONTRACT.md (version 1)."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

Decision = Literal["accept", "partial", "hold", "ask", "out_of_stock"]
InputFormat = Literal["text", "voice", "photo", "pdf"]
MatchStatus = Literal["matched", "ambiguous", "not_found"]


class OrderItem(BaseModel):
    item_code: Optional[str] = None
    qty: float
    match_confidence: float = Field(ge=0, le=1)
    raw_text: Optional[str] = None
    match_status: Optional[MatchStatus] = None


class CaseResult(BaseModel):
    case_id: str
    items: List[OrderItem]
    decision: Decision
    reason: str
    reply_language: str
    needs_approval: bool
    customer_id: Optional[str] = None
    input_format: Optional[InputFormat] = None
    input_language: Optional[str] = None
    reply_message: Optional[str] = None
    guard_passed: Optional[bool] = None


# Internal models for the extract step (Phase 2). NOT part of docs/CONTRACT.md.
class ExtractedItem(BaseModel):
    raw_text: str
    qty: float
    unit: Optional[str] = None


class ExtractedOrder(BaseModel):
    items: List[ExtractedItem]


# Internal models for customer resolution and the decide step (Phase 4). NOT part of docs/CONTRACT.md.
class Customer(BaseModel):
    customer_id: str
    name: str
    credit_limit: float
    outstanding: float
    pending_invoices: int
    last_payments: str  # "late N/M"; parsed in agent/decide.py


class CatalogueItem(BaseModel):
    item_code: str
    name_en: str
    name_hi: str
    aliases: List[str]
    price: float
    stock: int


class DecisionItem(BaseModel):
    item_code: Optional[str] = None
    qty: float
    match_status: MatchStatus
    candidates: List[str] = Field(default_factory=list)  # catalogue item_codes to offer when ambiguous (Phase 5 ask reply)


class DecisionResult(BaseModel):
    decision: Decision
    reason: str
    items: List[DecisionItem]
    needs_approval: bool
    order_value: Optional[float] = None  # None when the decision is ask (order not fully identified)


# Internal models for the reply and guard steps (Phase 5). NOT part of docs/CONTRACT.md.
class GuardResult(BaseModel):
    passed: bool
    label: str  # "Safe", "Unsafe", "Controversial", or "ERROR" / "UNKNOWN"
    error: Optional[str] = None
    elapsed_ms: Optional[int] = None


class ReplyDraft(BaseModel):
    text: str
    used_fallback: bool = False
    problem: Optional[str] = None  # why the fallback was used


# Internal models for the match step (Phase 3). NOT part of docs/CONTRACT.md.
class MatchCandidate(BaseModel):
    item_code: str
    name_en: str
    name_hi: str
    score: float  # reranker score (0..1); 1.0 for an exact alias hit


class MatchResult(BaseModel):
    raw_text: str
    item_code: Optional[str] = None  # set only when match_status == "matched"
    match_confidence: float = Field(ge=0, le=1)
    match_status: MatchStatus
    candidates: List[MatchCandidate] = Field(default_factory=list)  # top 3, best first
    decided_by: Optional[str] = None  # exact / rerank / pack / lexical / cosine / ambiguous / not_found
