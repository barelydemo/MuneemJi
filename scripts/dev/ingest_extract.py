"""Dev tool: run ingest then extract on one input file and print the results.

Usage (repo root): .\\.venv\\Scripts\\python.exe scripts/dev/ingest_extract.py <path>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # make `agent` importable

from agent.config import make_client  # noqa: E402
from agent.extract import extract_order_timed  # noqa: E402
from agent.ingest import guess_language, ingest  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/dev/ingest_extract.py <path>")
    client = make_client()
    try:
        ingested = ingest(sys.argv[1], client)
        print(f"== ingest: format={ingested.input_format} model={ingested.model} elapsed_ms={ingested.elapsed_ms} "
              f"language(heuristic)={guess_language(ingested.text)}")
        print(ingested.text)
        order, extract_ms = extract_order_timed(ingested.text, client)
        print(f"\n== extract: elapsed_ms={extract_ms}")
        print(order.model_dump_json(indent=2))
    finally:
        client.close()


if __name__ == "__main__":
    main()
