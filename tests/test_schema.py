from agent.schema import CaseResult


def test_example_from_contract_is_valid():
    example = {
        "case_id": "c04",
        "customer_id": "C002",
        "input_format": "pdf",
        "items": [
            {
                "raw_text": "Maggi 12 wala box",
                "item_code": "MAG-12",
                "qty": 2,
                "match_confidence": 0.91,
                "match_status": "matched",
            }
        ],
        "decision": "hold",
        "reason": "3 invoices pending, credit limit exceeded",
        "reply_language": "en",
        "needs_approval": True,
        "guard_passed": True,
    }
    result = CaseResult(**example)
    assert result.decision == "hold"
    assert result.needs_approval is True
