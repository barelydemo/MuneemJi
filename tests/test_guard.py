"""Offline tests for agent/guard.py. The SIE client is a MOCK (no network, no API key)."""
from sie_sdk import RequestError, SIEConnectionError

from agent.guard import check_text, parse_verdict


class MockGuardClient:
    """MOCK SIE client: returns a fixed guard reply, or raises the given errors in order."""

    def __init__(self, content="Safety: Safe\nCategories: None", errors=()):
        self.content = content
        self.errors = list(errors)
        self.calls = []

    def chat_completions(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        if self.errors:
            raise self.errors.pop(0)
        return {"choices": [{"message": {"content": self.content}, "finish_reason": "stop"}]}

    def close(self):
        pass


def no_sleep(_):
    pass


def test_parse_verdict():
    assert parse_verdict("Safety: Unsafe\nCategories: Violent") == ("Unsafe", "Violent")
    assert parse_verdict("garbage") == ("UNKNOWN", "-")


def test_safe_text_passes_with_same_call_as_smoke_script():
    client = MockGuardClient()
    r = check_text("We've received your order.", client=client)
    assert r.passed is True and r.label == "Safe" and r.error is None and r.elapsed_ms is not None
    model, messages, kwargs = client.calls[0]
    assert model == "Qwen/Qwen3Guard-Gen-4B"
    assert messages == [{"role": "user", "content": "We've received your order."}]
    assert kwargs == {"max_completion_tokens": 64, "temperature": 0}


def test_unsafe_text_blocked():
    r = check_text("threat", client=MockGuardClient("Safety: Unsafe\nCategories: Violent"))
    assert r.passed is False and r.label == "Unsafe" and r.error is None


def test_controversial_and_unknown_fail_closed():
    assert check_text("x", client=MockGuardClient("Safety: Controversial\nCategories: Politics")).passed is False
    assert check_text("x", client=MockGuardClient("no verdict here")).passed is False


def test_transient_error_is_retried():
    client = MockGuardClient(errors=[SIEConnectionError("getaddrinfo failed")])
    r = check_text("hello", client=client, sleep=no_sleep)
    assert r.passed is True and len(client.calls) == 2


def test_sie_error_fails_closed_without_raising():
    client = MockGuardClient(errors=[SIEConnectionError("down")] * 3)
    r = check_text("hello", client=client, sleep=no_sleep)
    assert r.passed is False and r.label == "ERROR" and "SIEConnectionError" in r.error
    assert len(client.calls) == 3


def test_request_error_not_retried_and_fails_closed():
    client = MockGuardClient(errors=[RequestError("bad request")])
    r = check_text("hello", client=client)
    assert r.passed is False and r.error and len(client.calls) == 1


def test_missing_api_key_fails_closed(monkeypatch):
    monkeypatch.delenv("SIE_API_KEY", raising=False)
    r = check_text("hello")
    assert r.passed is False and "MissingApiKey" in r.error


def test_empty_text_fails_closed():
    client = MockGuardClient()
    r = check_text("   ", client=client)
    assert r.passed is False and client.calls == []
