"""Offline tests for agent/ingest.py guess_language (Hinglish detection). No network."""
from pathlib import Path

import pytest

from agent.ingest import guess_language, read_pdf_text

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "cases" / "inputs"

# The full Whisper transcript is not stored in docs; this line is built from the transcript items recorded in
# docs/WORKLOG.md (Phase 2 live run: 'मैंगी बारावाला बॉक्स', 'आटा पांच किलो एक').
VOICE_TRANSCRIPT = "मैंगी बारावाला बॉक्स दो, और आटा पांच किलो एक भेज दीजिए।"


def test_c01_input_is_hinglish():
    assert guess_language((INPUTS / "c01.txt").read_text(encoding="utf-8")) == "hi-en"


def test_c05_input_is_hinglish():
    assert guess_language((INPUTS / "c05.txt").read_text(encoding="utf-8")) == "hi-en"


def test_c04_pdf_text_stays_english():
    assert guess_language(read_pdf_text(INPUTS / "c04.pdf")) == "en"


def test_devanagari_voice_transcript_is_hindi():
    assert guess_language(VOICE_TRANSCRIPT) == "hi"


def test_mixed_devanagari_and_roman_is_hinglish():
    assert guess_language("Maggi 12 wala box चाहिए") == "hi-en"


def test_mostly_devanagari_with_one_brand_word_is_hindi():
    assert guess_language("मुझे Maggi के दो बॉक्स चाहिए, जल्दी भेजिए") == "hi"


@pytest.mark.parametrize("text", [
    "Please send 10 boxes of Parle-G 100g, PO attached",
    "Please do send it to me",
    "",
])
def test_english_or_empty_is_en(text):
    assert guess_language(text) == "en"


def test_one_weak_marker_is_not_enough():
    assert guess_language("Send Tata salt today, ok ki?") == "en"  # 'ki' alone is weak


def test_two_weak_markers_are_enough():
    assert guess_language("Tata namak aur Parle ji jaldi") == "hi-en"
