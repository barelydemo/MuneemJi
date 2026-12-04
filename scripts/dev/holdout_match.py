"""Score agent/match.py on a held-out query set, with the thresholds in agent/config.py. No tuning, no config writes.

Usage: python scripts/dev/holdout_match.py
Reads data/matching_holdout.csv (same columns as data/matching_queries.csv). If it does not exist, says so and exits 0.
"""
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from calibrate_match import report  # noqa: E402  (same evaluation and printout as calibration)

from agent import match as m  # noqa: E402
from agent.config import COS_GAP, GAP_MIN, LEX_GAP, TOP_MIN, make_client  # noqa: E402
from agent.decide import load_catalogue  # noqa: E402

HOLDOUT = ROOT / "data" / "matching_holdout.csv"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    if not HOLDOUT.is_file():
        print(f"{HOLDOUT.relative_to(ROOT)} does not exist; nothing to score.")
        return
    rows = list(csv.DictReader(open(HOLDOUT, encoding="utf-8")))
    index = m.build_index(load_catalogue())
    client = make_client()
    try:
        start = time.perf_counter()
        scored = m.score_items([r["query"] for r in rows], client, index)
        print(f"latency: {len(rows)} queries {(time.perf_counter() - start) * 1000:.0f} ms (incl. catalogue embed)")
    finally:
        client.close()
    params = {"top_min": TOP_MIN, "gap_min": GAP_MIN, "lex_gap": LEX_GAP, "cos_gap": COS_GAP}
    report(rows, scored, index, params, "HOLDOUT (config values, no tuning)")


if __name__ == "__main__":
    main()
