#!/usr/bin/env python3
"""Compare MuneemJi actual output JSON files with expected demo JSON files."""

import argparse
import json
from pathlib import Path


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def compare_case(expected: dict, actual: dict) -> list[str]:
    """Return a list of differences; an empty list means the case passed."""
    differences = []

    fields = ("decision", "needs_approval", "reply_language")
    for field in fields:
        if expected.get(field) != actual.get(field):
            differences.append(
                f"{field}: expected {expected.get(field)!r}, "
                f"got {actual.get(field)!r}"
            )

    expected_items = expected.get("items", [])
    actual_items = actual.get("items", [])

    if len(expected_items) != len(actual_items):
        differences.append(
            f"items count: expected {len(expected_items)}, got {len(actual_items)}"
        )

    # Compare item fields by position, preserving the order in the buyer's request.
    for index, (expected_item, actual_item) in enumerate(
        zip(expected_items, actual_items), start=1
    ):
        for field in ("item_code", "qty"):
            if expected_item.get(field) != actual_item.get(field):
                differences.append(
                    f"item {index} {field}: expected "
                    f"{expected_item.get(field)!r}, got {actual_item.get(field)!r}"
                )

    return differences


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate MuneemJi actual JSON outputs against expected JSON."
    )
    parser.add_argument(
        "--expected", type=Path, default=Path("cases/expected"),
        help="Folder containing expected case JSON files (default: cases/expected)"
    )
    parser.add_argument(
        "--actual", type=Path, default=Path("cases/actual"),
        help="Folder containing actual case JSON files (default: cases/actual)"
    )
    args = parser.parse_args()

    if not args.expected.is_dir():
        parser.error(f"Expected folder not found: {args.expected}")
    if not args.actual.is_dir():
        parser.error(
            f"Actual folder not found: {args.actual}. "
            "Create it and place the pipeline's output JSON files there."
        )

    expected_files = sorted(args.expected.glob("c*.json"))
    if not expected_files:
        parser.error(f"No c*.json files found in {args.expected}")

    passed = 0
    total = len(expected_files)

    print("\nMUNEEMJI EVALUATION")
    print("=" * 40)

    for expected_path in expected_files:
        case_id = expected_path.stem
        actual_path = args.actual / expected_path.name

        if not actual_path.exists():
            print(f"{case_id}: FAIL")
            print("  - actual output file is missing")
            continue

        try:
            expected_data = load_json(expected_path)
            actual_data = load_json(actual_path)
        except (json.JSONDecodeError, OSError) as error:
            print(f"{case_id}: FAIL")
            print(f"  - could not read JSON: {error}")
            continue

        differences = compare_case(expected_data, actual_data)

        if differences:
            print(f"{case_id}: FAIL")
            for difference in differences:
                print(f"  - {difference}")
        else:
            print(f"{case_id}: PASS")
            passed += 1

    score = (passed / total) * 100
    print("=" * 40)
    print(f"Total: {passed}/{total}")
    print(f"Score: {score:.1f}%\n")


if __name__ == "__main__":
    main()
