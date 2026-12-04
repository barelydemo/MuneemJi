"""Run the demo cases end to end, write cases/actual/cNN.json, register approvals, then run eval/evaluate.py.

Usage: python scripts/run_cases.py [--case cNN]
Needs SIE_API_KEY (live SIE calls for guard, extraction, matching; voice and photo inputs also use SIE).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent import approval  # noqa: E402
from agent.ingest import FORMAT_BY_SUFFIX  # noqa: E402
from agent.pipeline import process_case  # noqa: E402

CASES = [f"c{n:02d}" for n in range(1, 6)]
INPUTS = ROOT / "cases" / "inputs"
ACTUAL = ROOT / "cases" / "actual"
SENDERS = ROOT / "cases" / "senders.json"


def find_input(case_id: str) -> Path | None:
    files = sorted(p for p in INPUTS.glob(f"{case_id}.*") if p.is_file())
    return files[0] if files else None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console default cannot print Devanagari
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, help="run only this case")
    args = parser.parse_args()

    senders = json.loads(SENDERS.read_text(encoding="utf-8")) if SENDERS.is_file() else {}
    wanted = [args.case] if args.case else CASES
    found = {c: find_input(c) for c in wanted}
    for c in wanted:
        if found[c] is None:
            print(f"{c}: MISSING (no file cases/inputs/{c}.*)")
    todo = [c for c in wanted if found[c] is not None]
    # photo first: the first OCR call can take ~140 s (cold start) and warms the model for later runs
    todo.sort(key=lambda c: FORMAT_BY_SUFFIX.get(found[c].suffix.lower()) != "photo")
    print("NOTE: a photo case needs OCR on SIE; the first OCR call may take ~140 s (cold start).")

    ACTUAL.mkdir(parents=True, exist_ok=True)
    for case_id in todo:
        start = time.perf_counter()
        try:
            result = process_case(case_id, found[case_id], sender_customer_id=senders.get(case_id))
        except Exception as err:  # never stop the whole run because of one case
            print(f"{case_id}: ERROR {type(err).__name__}: {err} (no output written)")
            continue
        (ACTUAL / f"{case_id}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
        status = approval.register(result)
        items = ", ".join(f"{i['item_code']} x{i['qty']:g} ({i['match_status']})" for i in result["items"])
        print(f"\n{case_id} [{found[case_id].name}] decision={result['decision']} customer={result['customer_id']} "
              f"lang={result['input_language']}->{result['reply_language']} needs_approval={result['needs_approval']} "
              f"approval={status} guard_passed={result['guard_passed']} ({(time.perf_counter() - start):.1f} s)")
        print(f"  items: {items or '-'}")
        print(f"  reason: {result['reason']}")
        print(f"  reply: {result['reply_message']}")
        print(f"  timings_ms: {result['timings_ms']}")

    print("\nRunning eval/evaluate.py ...")
    out = subprocess.run([sys.executable, "eval/evaluate.py"], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8")
    print(out.stdout + out.stderr)


if __name__ == "__main__":
    main()
