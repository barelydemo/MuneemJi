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
