"""Offline Phase 2 tests: no network, no API key. Fake SIE responses are labelled MOCK."""
from pathlib import Path

import pytest
from pydantic import ValidationError
from pypdf import PdfWriter
from sie_sdk import RequestError, SIEConnectionError

from agent import extract as extract_mod
from agent.extract import ExtractionError, extract_order_timed
from agent.ingest import (
    NeedsOcrFallback,
    UnsupportedInput,
    detect_format,
    guess_language,
    html_table_to_text,
    ingest,
)
from agent.schema import ExtractedOrder
from agent.sie_utils import with_retry


@pytest.mark.parametrize(
    "name, expected",
    [("a.txt", "text"), ("b.MP4", "voice"), ("c.ogg", "voice"), ("d.wav", "voice"),
     ("e.png", "photo"), ("f.JPG", "photo"), ("g.jpeg", "photo"), ("h.pdf", "pdf")],
)
def test_detect_format_routes_by_extension(name, expected):
    assert detect_format(Path(name)) == expected


def test_detect_format_rejects_unknown_extension():
    with pytest.raises(UnsupportedInput):
        detect_format(Path("order.docx"))


def test_ingest_text_file_needs_no_network(tmp_path):
    f = tmp_path / "c01.txt"
    f.write_text("Bhaiya 2 box मैगी bhej do\n", encoding="utf-8")
    result = ingest(f)
    assert result.input_format == "text"
    assert result.text == "Bhaiya 2 box मैगी bhej do"
    assert result.model is None


def test_guess_language_heuristic():
    assert guess_language("आटा पांच किलो") == "hi"
    assert guess_language("Bhaiya 2 box मैगी") == "hi"
    assert guess_language("bhaiya do carton maggi") == "en"  # Hinglish in Roman script -> "en" (known limit)


def test_retry_retries_transient_errors_then_succeeds():
    calls = {"n": 0}
    sleeps: list[float] = []

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise SIEConnectionError("[Errno 11001] getaddrinfo failed")
        return "ok"

    assert with_retry(flaky, sleep=sleeps.append) == "ok"
    assert calls["n"] == 3
    assert len(sleeps) == 2


def test_retry_gives_up_after_three_transient_errors():
    calls = {"n": 0}

    def always_down():
        calls["n"] += 1
        raise SIEConnectionError("timeout")

    with pytest.raises(SIEConnectionError):
        with_retry(always_down, sleep=lambda s: None)
    assert calls["n"] == 3


def test_retry_never_retries_non_transient_errors():
    calls = {"n": 0}

    def bad_request():
        calls["n"] += 1
        raise RequestError("Model 'x' not found")

    with pytest.raises(RequestError):
        with_retry(bad_request, sleep=lambda s: None)
    assert calls["n"] == 1


def test_pdf_without_text_layer_raises_needs_ocr_fallback(tmp_path):
    pdf = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with pdf.open("wb") as fh:
        writer.write(fh)
    with pytest.raises(NeedsOcrFallback):
        ingest(pdf)


def test_html_table_to_text_mock_ocr_output():
    # MOCK: shape copied from a real LightOnOCR-3-4B response in Phase 1.
    html = "<table>\n<tr>\n<td>①</td>\n<td>मैगी 12 बाला सोबी</td>\n<td>2</td>\n</tr>\n<tr><td>②</td><td>आटा 5 किलो</td><td>3</td></tr>\n</table>"
    assert html_table_to_text(html) == "① | मैगी 12 बाला सोबी | 2\n② | आटा 5 किलो | 3"


def test_html_table_to_text_mock_literal_escaped_newlines():
    # MOCK: in a live run LightOnOCR separated rows with literal "\r\n" characters.
    html = "<tr><td>①</td><td>आटा 5 किलो</td><td>3</td></tr>\\r\\n<tr><td>②</td><td>मैगी 4 Pack</td><td>5</td></tr>"
    assert html_table_to_text(html) == "① | आटा 5 किलो | 3\n② | मैगी 4 Pack | 5"


def test_extracted_order_validation():
    order = ExtractedOrder.model_validate({"items": [{"raw_text": "Aashirvaad atta 5 kg", "qty": 10, "unit": "bag"}]})
    assert order.items[0].qty == 10
    assert ExtractedOrder.model_validate({"items": [{"raw_text": "atta", "qty": 1, "unit": None}]}).items[0].unit is None
    with pytest.raises(ValidationError):
        ExtractedOrder.model_validate({"items": [{"raw_text": "atta", "unit": "kg"}]})  # qty missing
    with pytest.raises(ValidationError):
        ExtractedOrder.model_validate({"items": [{"raw_text": "atta", "qty": "lots", "unit": "kg"}]})


class MockClient:
    """MOCK SIE client: returns canned chat_completions answers, no network."""

    def __init__(self, contents: list[str]):
        self.contents = contents
        self.calls = 0

    def chat_completions(self, *args, **kwargs):
        content = self.contents[self.calls]
        self.calls += 1
        return {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]}

    def close(self):
        pass


def test_extract_mock_retries_once_on_invalid_json(monkeypatch):
    monkeypatch.delenv("SIE_CACHE", raising=False)
    client = MockClient(["not json", '{"items": [{"raw_text": "Maggi 12 wala", "qty": 2, "unit": "box"}]}'])
    order, _ = extract_order_timed("2 box Maggi 12 wala", client)
    assert client.calls == 2
    assert order.items[0].raw_text == "Maggi 12 wala"


def test_extract_mock_raises_after_second_invalid_answer(monkeypatch):
    monkeypatch.delenv("SIE_CACHE", raising=False)
    client = MockClient(["not json", '{"items": [{"raw_text": "x"}]}'])
    with pytest.raises(ExtractionError):
        extract_order_timed("2 box Maggi", client)
    assert client.calls == extract_mod.MAX_ATTEMPTS


def test_extract_empty_text_makes_no_model_call():
    client = MockClient([])
    order, elapsed = extract_order_timed("   ", client)
    assert order.items == [] and elapsed == 0 and client.calls == 0
