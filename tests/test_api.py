"""Offline tests for api/main.py. agent.pipeline.process_case is MOCKED (no SIE); every store is a temp folder."""
import json

import pytest
from fastapi.testclient import TestClient

from api import main


def fake_result(case_id, decision="accept", needs=True, customer="C001"):
    return {"case_id": case_id, "customer_id": customer, "input_format": "text", "input_language": "hi-en",
            "items": [{"raw_text": "Maggi 12 wala box", "item_code": "MAG-12", "qty": 2,
                       "match_confidence": 1.0, "match_status": "matched"}],
            "decision": decision, "reason": "MOCK reason", "reply_language": "hi", "needs_approval": needs,
            "reply_message": "MOCK reply", "guard_passed": True, "order_value": 288.0, "timings_ms": {"total": 1}}


@pytest.fixture
def api(tmp_path, monkeypatch):
    """TestClient with temp folders and a MOCK pipeline. calls: list of (case_id, path, sender) seen."""
    for name in ("UPLOADS", "RESULTS", "ACTUAL", "INPUTS", "APPROVAL_DIR"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(main, name, tmp_path / name)
    monkeypatch.setattr(main, "SENDERS", tmp_path / "senders.json")
    calls = []
    outcome = {"decision": "accept", "needs": True}

    def mock_process_case(case_id, path, sender_customer_id=None):
        calls.append((case_id, path, sender_customer_id))
        return fake_result(case_id, outcome["decision"], outcome["needs"], sender_customer_id or "C001")

    monkeypatch.setattr(main, "process_case", mock_process_case)
    client = TestClient(main.app, raise_server_exceptions=False)
    client.calls, client.outcome, client.tmp = calls, outcome, tmp_path
    return client


def commits(api):
    log = api.tmp / "APPROVAL_DIR" / "committed_orders.jsonl"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_health(api):
    assert api.get("/health").json() == {"status": "ok"}


def test_customers_has_no_financial_fields(api):
    body = api.get("/customers").json()
    assert {"customer_id": "C001", "name": "Sharma General Stores"} in body
    assert all(set(c) == {"customer_id", "name"} for c in body)


def test_process_pasted_text(api):
    r = api.post("/process", data={"text": "2 box Maggi 12 wala - Sharma General Stores"})
    assert r.status_code == 200
    body = r.json()
    assert body["case_id"].startswith("live-") and body["decision"] == "accept"
    assert body["approval_status"] == "pending" and body["items"][0]["name"] == "Maggi Noodles 12-pack box"
    case_id, path, sender = api.calls[0]
    assert path.read_text(encoding="utf-8").startswith("2 box Maggi") and path.name == "order.txt"
    assert sender is None
    assert (api.tmp / "RESULTS" / f"{case_id}.json").is_file()


def test_process_file_with_customer(api):
    r = api.post("/process", files={"file": ("po.pdf", b"%PDF-1.4 fake", "application/pdf")},
                 data={"customer_id": "C002"})
    assert r.status_code == 200 and api.calls[0][2] == "C002" and api.calls[0][1].suffix == ".pdf"


@pytest.mark.parametrize("kwargs, status, msg", [
    ({}, 400, "exactly one"),
    ({"data": {"text": "x"}, "files": {"file": ("a.txt", b"y", "text/plain")}}, 400, "exactly one"),
    ({"files": {"file": ("evil.exe", b"MZ", "application/octet-stream")}}, 400, "unsupported file type"),
    ({"files": {"file": ("a.txt", b"", "text/plain")}}, 400, "empty file"),
    ({"data": {"text": "hi", "customer_id": "C999"}}, 400, "unknown customer_id"),
])
def test_process_errors_are_json(api, kwargs, status, msg):
    r = api.post("/process", **kwargs)
    assert r.status_code == status and msg in r.json()["error"]
    assert api.calls == []


def test_process_unexpected_error_is_json_without_trace(api, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret detail sk-sie-should-not-leak")
    monkeypatch.setattr(main, "process_case", boom)
    r = api.post("/process", data={"text": "hello"})
    assert r.status_code == 500 and r.json() == {"error": "internal error (RuntimeError)"}


def test_demo_missing_input_404(api):
    r = api.post("/demo/c03")
    assert r.status_code == 404 and "missing" in r.json()["error"]
    assert api.post("/demo/c99").status_code == 404


def test_demo_uses_senders(api):
    (api.tmp / "INPUTS" / "c02.ogg").write_bytes(b"audio")
    (api.tmp / "senders.json").write_text(json.dumps({"c02": "C001"}), encoding="utf-8")
    r = api.post("/demo/c02")
    assert r.status_code == 200 and api.calls[0][0] == "c02" and api.calls[0][2] == "C001"


def test_approve_pending_commits_once(api):
    case_id = api.post("/process", data={"text": "order"}).json()["case_id"]
    r = api.post(f"/approve/{case_id}", json={"approver": "sagar"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    line = r.json()["committed_order"]
    assert line["case_id"] == case_id and line["approver"] == "sagar" and line["order_value"] == 288.0
    assert len(commits(api)) == 1
    assert api.get(f"/cases/{case_id}").json()["approval_status"] == "approved"


def test_approve_twice_no_double_commit(api):
    case_id = api.post("/process", data={"text": "order"}).json()["case_id"]
    api.post(f"/approve/{case_id}")
    r = api.post(f"/approve/{case_id}")
    assert r.status_code == 409 and "approved" in r.json()["error"]
    assert len(commits(api)) == 1


def test_approve_hold_case_409(api):
    api.outcome.update(decision="hold", needs=False)
    case_id = api.post("/process", data={"text": "order"}).json()["case_id"]
    r = api.post(f"/approve/{case_id}")
    assert r.status_code == 409 and "never be approved" in r.json()["error"]
    assert commits(api) == []


def test_reject(api):
    case_id = api.post("/process", data={"text": "order"}).json()["case_id"]
    r = api.post(f"/reject/{case_id}", json={"approver": "sagar", "note": "wrong price"})
    assert r.status_code == 200 and r.json()["status"] == "rejected" and r.json()["note"] == "wrong price"
    assert api.post(f"/approve/{case_id}").status_code == 409
    assert commits(api) == []


def test_unknown_case_404(api):
    assert api.get("/cases/nope").status_code == 404
    assert api.post("/approve/nope").status_code == 404
    assert api.post("/reject/nope").status_code == 404
    assert api.get("/cases/bad%20id!").status_code == 400


def test_cases_lists_actual_and_live(api):
    (api.tmp / "ACTUAL" / "c04.json").write_text(json.dumps(fake_result("c04", "hold", False, "C002")),
                                                 encoding="utf-8")
    live = api.post("/process", data={"text": "order"}).json()["case_id"]
    listed = {c["case_id"]: c for c in api.get("/cases").json()}
    assert listed["c04"]["decision"] == "hold" and listed["c04"]["approval_status"] is None
    assert listed[live]["approval_status"] == "pending"


def test_cors_allows_only_localhost_3000(api):
    ok = api.get("/health", headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = api.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers
