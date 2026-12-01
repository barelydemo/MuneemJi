"""Smoke test: read the text layer of a PDF with pypdf (no SIE, no network).

Usage: python scripts/smoke/pdf_text.py <file.pdf>
"""
import sys
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MIN_TEXT_CHARS = 20  # below this we treat the PDF as a scan with no text layer


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/smoke/pdf_text.py <file.pdf>")
    path = Path(sys.argv[1])
    if not path.is_file() or path.suffix.lower() != ".pdf":
        sys.exit(f"ERROR: PDF file not found: {path}")
    try:
        reader = PdfReader(path)
    except PdfReadError as err:
        sys.exit(f"ERROR: could not open PDF: {err}")

    pages = [page.extract_text() or "" for page in reader.pages]
    print(f"Pages: {len(pages)}")
    if len("".join(pages).strip()) < MIN_TEXT_CHARS:
        print("NO TEXT LAYER: would need OCR fallback")
        return
    for number, text in enumerate(pages, start=1):
        print(f"\n----- page {number} -----\n{text}")


if __name__ == "__main__":
    main()
