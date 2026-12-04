"""Human approval step. File-backed store: .cache/approvals.json; commits go to .cache/committed_orders.jsonl.

States: not_required (hold / ask / out_of_stock, or needs_approval false), pending, approved, rejected.
Only pending -> approved (commit) or pending -> rejected. A commit is written at most once per case_id.
Timestamps are UTC ISO 8601 with 'Z'.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STORE_DIR = Path(__file__).resolve().parents[1] / ".cache"
APPROVABLE_DECISIONS = ("accept", "partial")  # hold, ask, out_of_stock can never be approved or committed
FINAL_STATES = ("approved", "rejected")


class ApprovalError(RuntimeError):
    """An approval action is not allowed in the case's current state."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _paths(store_dir: Path) -> tuple[Path, Path]:
    return store_dir / "approvals.json", store_dir / "committed_orders.jsonl"


def _load(store_dir: Path) -> dict[str, dict[str, Any]]:
    path, _ = _paths(store_dir)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _save(store_dir: Path, data: dict[str, dict[str, Any]]) -> None:
    store_dir.mkdir(parents=True, exist_ok=True)
    path, _ = _paths(store_dir)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # atomic on the same filesystem


def _committed_ids(store_dir: Path) -> set[str]:
    _, log = _paths(store_dir)
    if not log.is_file():
        return set()
    return {json.loads(line)["case_id"] for line in log.read_text(encoding="utf-8").splitlines() if line.strip()}


def register(case_result: dict[str, Any], store_dir: Path = STORE_DIR) -> str:
    """Record a processed case. Returns its status. A case already approved or rejected is left unchanged."""
    data = _load(store_dir)
    case_id = case_result["case_id"]
    existing = data.get(case_id)
    if existing and existing["status"] in FINAL_STATES:
        return existing["status"]
    needs = bool(case_result.get("needs_approval")) and case_result.get("decision") in APPROVABLE_DECISIONS
    data[case_id] = {
        "case_id": case_id,
        "status": "pending" if needs else "not_required",
        "decision": case_result.get("decision"),
        "customer_id": case_result.get("customer_id"),
        "items": [{"item_code": i.get("item_code"), "qty": i.get("qty")} for i in case_result.get("items", [])],
        "order_value": case_result.get("order_value"),
        "registered_at": _now(),
        "history": [],
    }
    _save(store_dir, data)
    return data[case_id]["status"]


def get(case_id: str, store_dir: Path = STORE_DIR) -> dict[str, Any] | None:
    return _load(store_dir).get(case_id)


def list_pending(store_dir: Path = STORE_DIR) -> list[dict[str, Any]]:
    return [r for r in _load(store_dir).values() if r["status"] == "pending"]


def _pending_record(data: dict[str, dict[str, Any]], case_id: str, action: str) -> dict[str, Any]:
    record = data.get(case_id)
    if record is None:
        raise ApprovalError(f"cannot {action} {case_id}: case is not registered")
    if record["decision"] not in APPROVABLE_DECISIONS:
        raise ApprovalError(f"cannot {action} {case_id}: decision '{record['decision']}' can never be approved")
    if record["status"] != "pending":
        raise ApprovalError(f"cannot {action} {case_id}: status is '{record['status']}', only 'pending' allowed")
    return record


def approve(case_id: str, approver: str, store_dir: Path = STORE_DIR) -> dict[str, Any]:
    """pending -> approved, and commit the order once (append to committed_orders.jsonl)."""
    data = _load(store_dir)
    record = _pending_record(data, case_id, "approve")
    now = _now()
    if case_id not in _committed_ids(store_dir):  # guards against a crash between commit and status save
        store_dir.mkdir(parents=True, exist_ok=True)
        _, log = _paths(store_dir)
        line = {"case_id": case_id, "customer_id": record["customer_id"], "items": record["items"],
                "order_value": record["order_value"], "approver": approver, "timestamp": now}
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    record["status"] = "approved"
    record["history"].append({"action": "approve", "by": approver, "at": now})
    _save(store_dir, data)
    return record


def reject(case_id: str, approver: str, note: str | None = None, store_dir: Path = STORE_DIR) -> dict[str, Any]:
    """pending -> rejected. Nothing is committed."""
    data = _load(store_dir)
    record = _pending_record(data, case_id, "reject")
    record["status"] = "rejected"
    record["history"].append({"action": "reject", "by": approver, "at": _now(), "note": note})
    _save(store_dir, data)
    return record
