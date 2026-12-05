"""HTTP API for MuneemJi: runs agent.pipeline on uploads or demo inputs, and exposes the approval step.

Run: uvicorn api.main:app --port 8000   (from the repo root, with the venv active)
Slow work: a cold OCR call can take ~140 s; the endpoints are sync (run in FastAPI's threadpool) and add no timeout.
Errors are always JSON {"error": "..."}; no stack traces, no env values.
"""
import json
import re
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agent import approval
from agent.customer import load_customers
from agent.decide import load_catalogue
from agent.ingest import FORMAT_BY_SUFFIX
from agent.pipeline import process_case

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
UPLOADS = CACHE / "uploads"
RESULTS = CACHE / "results"          # every result produced through the API (live and demo)
ACTUAL = ROOT / "cases" / "actual"   # results written by scripts/run_cases.py (read only here)
INPUTS = ROOT / "cases" / "inputs"
SENDERS = ROOT / "cases" / "senders.json"
APPROVAL_DIR = approval.STORE_DIR

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
DEMO_CASES = [f"c{n:02d}" for n in range(1, 6)]
CASE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

app = FastAPI(title="MuneemJi API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- errors: always {"error": "..."} ----------------------------------------------------

@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
    return JSONResponse(status_code=422, content={"error": f"invalid request: {fields}"})


@app.exception_handler(Exception)
async def internal_error(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": f"internal error ({type(exc).__name__})"})


# --- helpers ----------------------------------------------------------------------------

def _check_case_id(case_id: str) -> None:
    if not CASE_ID_RE.match(case_id):
        raise HTTPException(status_code=400, detail="invalid case_id")


def _save_result(result: dict[str, Any]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{result['case_id']}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")


def _load_result(case_id: str) -> dict[str, Any] | None:
    for folder in (RESULTS, ACTUAL):  # an API run is newer than a run_cases.py file
        path = folder / f"{case_id}.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def _approval_status(case_id: str) -> str | None:
    record = approval.get(case_id, store_dir=APPROVAL_DIR)
    return record["status"] if record else None


def _response(result: dict[str, Any]) -> dict[str, Any]:
    """Result + approval_status + item names for display (the stored result is not changed)."""
    catalogue = load_catalogue()
    out = dict(result)
    out["items"] = [{**i, "name": catalogue[i["item_code"]].name_en if i.get("item_code") in catalogue else None}
                    for i in result.get("items", [])]
    out["approval_status"] = _approval_status(result["case_id"])
    return out


def _run(case_id: str, path: Path, customer_id: str | None) -> dict[str, Any]:
    result = process_case(case_id, path, sender_customer_id=customer_id)
    _save_result(result)
    approval.register(result, store_dir=APPROVAL_DIR)
    return _response(result)


def _committed_line(case_id: str) -> dict[str, Any] | None:
    log = APPROVAL_DIR / "committed_orders.jsonl"
    if not log.is_file():
        return None
    lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    return next((x for x in reversed(lines) if x.get("case_id") == case_id), None)


# --- endpoints --------------------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/customers")
def customers() -> list[dict]:
    """Ids and shop names only (no credit or payment data)."""
    return [{"customer_id": c.customer_id, "name": c.name} for c in load_customers().values()]


@app.post("/process")
def process(file: Optional[UploadFile] = File(None), text: Optional[str] = Form(None),
            customer_id: Optional[str] = Form(None)) -> dict:
    """Run the pipeline on an uploaded file OR pasted text. Optional customer_id = the sender."""
    has_text = bool(text and text.strip())
    if (file is None) == (not has_text):
        raise HTTPException(status_code=400, detail="send exactly one of: file, text")
    customer_id = (customer_id or "").strip() or None
    if customer_id and customer_id not in load_customers():
        raise HTTPException(status_code=400, detail=f"unknown customer_id {customer_id!r}")

    short = uuid.uuid4().hex[:8]
    folder = UPLOADS / short
    if file is not None:
        name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename or "upload").name)
        if Path(name).suffix.lower() not in FORMAT_BY_SUFFIX:
            raise HTTPException(status_code=400,
                                detail=f"unsupported file type; allowed: {', '.join(sorted(FORMAT_BY_SUFFIX))}")
        data = file.file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="file too large (max 20 MB)")
        if not data:
            raise HTTPException(status_code=400, detail="empty file")
    else:
        name, data = "order.txt", text.encode("utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    return _run(f"live-{short}", path, customer_id)


@app.post("/demo/{case_id}")
def demo(case_id: str) -> dict:
    """Run one demo input from cases/inputs/ (sender from cases/senders.json, like scripts/run_cases.py)."""
    if case_id not in DEMO_CASES:
        raise HTTPException(status_code=404, detail=f"unknown demo case {case_id!r}")
    files = sorted(p for p in INPUTS.glob(f"{case_id}.*") if p.is_file())
    if not files:
        raise HTTPException(status_code=404, detail=f"input for {case_id} is missing in cases/inputs/")
    senders = json.loads(SENDERS.read_text(encoding="utf-8")) if SENDERS.is_file() else {}
    return _run(case_id, files[0], senders.get(case_id))


@app.get("/cases")
def list_cases() -> list[dict]:
    ids = sorted({p.stem for folder in (ACTUAL, RESULTS) if folder.is_dir() for p in folder.glob("*.json")})
    out = []
    for case_id in ids:
        r = _load_result(case_id)
        if r is not None:
            out.append({"case_id": case_id, "decision": r.get("decision"), "customer_id": r.get("customer_id"),
                        "approval_status": _approval_status(case_id)})
    return out


@app.get("/cases/{case_id}")
def get_case(case_id: str) -> dict:
    _check_case_id(case_id)
    r = _load_result(case_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"case {case_id!r} not found")
    return _response(r)


class ApproveBody(BaseModel):
    approver: str = "sagar"


class RejectBody(BaseModel):
    approver: str = "sagar"
    note: Optional[str] = None


def _registered(case_id: str) -> None:
    _check_case_id(case_id)
    if approval.get(case_id, store_dir=APPROVAL_DIR) is None:
        raise HTTPException(status_code=404, detail=f"case {case_id!r} is not registered for approval")


@app.post("/approve/{case_id}")
def approve(case_id: str, body: Optional[ApproveBody] = None) -> dict:
    _registered(case_id)
    body = body or ApproveBody()
    try:
        record = approval.approve(case_id, body.approver, store_dir=APPROVAL_DIR)
    except approval.ApprovalError as err:
        raise HTTPException(status_code=409, detail=str(err)) from None
    return {"case_id": case_id, "status": record["status"], "committed_order": _committed_line(case_id)}


@app.post("/reject/{case_id}")
def reject(case_id: str, body: Optional[RejectBody] = None) -> dict:
    _registered(case_id)
    body = body or RejectBody()
    try:
        record = approval.reject(case_id, body.approver, note=body.note, store_dir=APPROVAL_DIR)
    except approval.ApprovalError as err:
        raise HTTPException(status_code=409, detail=str(err)) from None
    return {"case_id": case_id, "status": record["status"], "note": body.note}
