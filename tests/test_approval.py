"""Offline tests for agent/approval.py (store in a temp folder, never the real .cache/)."""
import json

import pytest

from agent import approval
from agent.approval import ApprovalError


def case(case_id="c01", decision="accept", needs=True):
    return {"case_id": case_id, "customer_id": "C001", "decision": decision, "needs_approval": needs,
            "items": [{"item_code": "MAG-12", "qty": 2, "match_confidence": 1.0}], "order_value": 288.0}


def commits(store):
    log = store / "committed_orders.jsonl"
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def test_register_creates_store_and_sets_pending(tmp_path):
    store = tmp_path / "cache"
    assert approval.register(case(), store) == "pending"
    assert (store / "approvals.json").is_file()
    assert [r["case_id"] for r in approval.list_pending(store)] == ["c01"]


@pytest.mark.parametrize("decision", ["hold", "ask", "out_of_stock"])
def test_register_not_required_for_non_commit_decisions(tmp_path, decision):
    assert approval.register(case(decision=decision, needs=False), tmp_path) == "not_required"
    assert approval.list_pending(tmp_path) == []


def test_approve_commits_once(tmp_path):
    approval.register(case(), tmp_path)
    record = approval.approve("c01", "sagar", tmp_path)
    assert record["status"] == "approved"
    [line] = commits(tmp_path)
    assert line["case_id"] == "c01" and line["approver"] == "sagar" and line["order_value"] == 288.0
    assert line["items"] == [{"item_code": "MAG-12", "qty": 2}] and line["timestamp"].endswith("Z")


def test_approve_twice_is_refused_and_never_commits_twice(tmp_path):
    approval.register(case(), tmp_path)
    approval.approve("c01", "sagar", tmp_path)
    with pytest.raises(ApprovalError, match="approved"):
        approval.approve("c01", "sagar", tmp_path)
    assert len(commits(tmp_path)) == 1


def test_reregister_after_approval_does_not_reopen(tmp_path):
    approval.register(case(), tmp_path)
    approval.approve("c01", "sagar", tmp_path)
    assert approval.register(case(), tmp_path) == "approved"
    with pytest.raises(ApprovalError):
        approval.approve("c01", "sagar", tmp_path)
    assert len(commits(tmp_path)) == 1


def test_crash_after_commit_does_not_double_commit(tmp_path):
    approval.register(case(), tmp_path)
    (tmp_path / "committed_orders.jsonl").write_text(json.dumps({"case_id": "c01"}) + "\n", encoding="utf-8")
    approval.approve("c01", "sagar", tmp_path)  # status was still pending (simulated crash before save)
    assert len(commits(tmp_path)) == 1


@pytest.mark.parametrize("decision", ["hold", "ask", "out_of_stock"])
def test_approve_on_non_commit_decision_refused(tmp_path, decision):
    approval.register(case(decision=decision, needs=False), tmp_path)
    with pytest.raises(ApprovalError, match="never be approved"):
        approval.approve("c01", "sagar", tmp_path)
    assert commits(tmp_path) == []


def test_hold_with_needs_approval_true_still_not_approvable(tmp_path):
    assert approval.register(case(decision="hold", needs=True), tmp_path) == "not_required"
    with pytest.raises(ApprovalError):
        approval.approve("c01", "sagar", tmp_path)


def test_reject(tmp_path):
    approval.register(case(), tmp_path)
    record = approval.reject("c01", "sagar", note="price check", store_dir=tmp_path)
    assert record["status"] == "rejected" and record["history"][-1]["note"] == "price check"
    with pytest.raises(ApprovalError):
        approval.approve("c01", "sagar", tmp_path)
    assert commits(tmp_path) == [] and approval.list_pending(tmp_path) == []


def test_unknown_case_refused(tmp_path):
    with pytest.raises(ApprovalError, match="not registered"):
        approval.approve("c99", "sagar", tmp_path)
    assert approval.get("c99", tmp_path) is None
