"""Calibrate the match thresholds on data/matching_queries.csv (live SIE calls, one pass; grid search is offline).

Usage: python scripts/dev/calibrate_match.py
Prints accuracy (overall, per language), wrong confident matches, wrong rows with top-3 and the deciding step,
then a TOP_MIN x GAP_MIN x LEX_GAP x COS_GAP grid. Does NOT write anything to agent/config.py.
Queries go through the same path as match_items: exact hit first (no SIE), else reranker + checks.
"""
import csv
import itertools
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agent import match as m  # noqa: E402
from agent.config import COS_GAP, GAP_MIN, LEX_GAP, TOP_MIN, make_client  # noqa: E402
from agent.decide import load_catalogue  # noqa: E402

QUERIES = ROOT / "data" / "matching_queries.csv"
GRID = {
    "top_min": [0.5, 0.7, 0.85, 0.9, 0.95, 0.99],
    "gap_min": [0.01, 0.02, 0.05, 0.1, 0.2],
    "lex_gap": [0.1, 0.2, 0.25, 0.34, 0.5],
    "cos_gap": [0.01, 0.03, 0.05, 0.1, 9.0],  # 9.0 = cosine tie-break off
}


def outcome(result) -> str:
    if result.match_status == "matched":
        return result.item_code
    return "ask" if result.match_status == "ambiguous" else "not_found"


def evaluate(rows, scored, index, params):
    results = [m.exact_match(r["query"], index) or m.resolve(r["query"], s, index, None, **params)
               for r, s in zip(rows, scored)]
    got = [outcome(x) for x in results]
    correct = [g == r["correct_item_code"] for g, r in zip(got, rows)]
    wrong_confident = sum(1 for x, r in zip(results, rows)
                          if x.match_status == "matched" and x.item_code != r["correct_item_code"])
    return results, got, correct, wrong_confident


def report(rows, scored, index, params, title):
    results, got, correct, wrong_conf = evaluate(rows, scored, index, params)
    print(f"\n=== {title}: " + " ".join(f"{k.upper()}={v}" for k, v in params.items()) + " ===")
    print(f"overall accuracy: {sum(correct)}/{len(rows)} = {sum(correct) / len(rows):.1%}")
    for lang in ("hinglish", "hi", "en"):
        idx = [i for i, r in enumerate(rows) if r["language"] == lang]
        print(f"  {lang:<8} {sum(correct[i] for i in idx)}/{len(idx)}")
    print(f"wrong confident matches (matched to a wrong item): {wrong_conf}")
    steps = {}
    for x in results:
        steps[x.decided_by] = steps.get(x.decided_by, 0) + 1
    print("decided by: " + ", ".join(f"{k} {v}" for k, v in sorted(steps.items())))
    print("wrong rows:")
    for r, g, ok, x, s in zip(rows, got, correct, results, scored):
        if not ok:
            top3 = ", ".join(f"{c} {sc:.3f}/cos {cs:.3f}" for c, sc, cs in s[:3])
            print(f"  {r['query']!r} expected={r['correct_item_code']} got={g} step={x.decided_by} "
                  f"pack={sorted(m.pack_numbers(r['query']))} cands={[c.item_code for c in x.candidates]} top3=[{top3}]")
    return sum(correct) / len(rows), wrong_conf


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    rows = list(csv.DictReader(open(QUERIES, encoding="utf-8")))
    index = m.build_index(load_catalogue())
    exact = [m.exact_match(r["query"], index) is not None for r in rows]
    print(f"exact alias hits (no SIE): {sum(exact)}/{len(rows)}")
    client = make_client()
    try:
        t0 = time.perf_counter()
        m._doc_vectors(client, index)
        t1 = time.perf_counter()
        scored = m.score_items([r["query"] for r in rows], client, index)  # all rows, so the grid sees scores
        t2 = time.perf_counter()
    finally:
        client.close()
    print(f"latency: embed {len(index.docs)} catalogue docs {(t1 - t0) * 1000:.0f} ms; "
          f"embed {len(rows)} queries + {len(rows)} reranks {(t2 - t1) * 1000:.0f} ms "
          f"({(t2 - t1) * 1000 / len(rows):.0f} ms per query)")

    start = {"top_min": TOP_MIN, "gap_min": GAP_MIN, "lex_gap": LEX_GAP, "cos_gap": COS_GAP}
    before_acc, before_wc = report(rows, scored, index, start, "BEFORE (config values)")

    grid = []
    for values in itertools.product(*GRID.values()):
        params = dict(zip(GRID, values))
        _, _, correct, wc = evaluate(rows, scored, index, params)
        # fewest wrong confident, then most correct, then the most cautious pair (big gaps, high top_min)
        grid.append((wc, -sum(correct), -params["gap_min"], -params["top_min"], -params["lex_gap"],
                     -params["cos_gap"], params))
    grid.sort(key=lambda g: g[:6])
    best = grid[0]
    ties = [g[6] for g in grid if g[:2] == best[:2]]
    print(f"\ngrid: {len(grid)} combinations; best = {best[0]} wrong confident, {-best[1]} correct; "
          f"{len(ties)} combinations tie")
    for key in GRID:
        print(f"  {key} values among ties: {sorted({t[key] for t in ties})}")
    print("tie-break: largest GAP_MIN, TOP_MIN, LEX_GAP, COS_GAP (the most cautious)")
    after_acc, after_wc = report(rows, scored, index, best[6], "AFTER (chosen)")
    print("\nchosen: " + " ".join(f"{k.upper()}={v}" for k, v in best[6].items()))
    print(f"accuracy before {before_acc:.1%} (wrong confident {before_wc}) -> after {after_acc:.1%} "
          f"(wrong confident {after_wc})")


if __name__ == "__main__":
    main()
