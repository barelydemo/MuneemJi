"""HTTP API for MuneemJi. Skeleton only: the pipeline is not wired in yet."""
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="MuneemJi API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/process")
async def process(
    customer_id: str = Form(...),
    file: Optional[UploadFile] = File(None),
    text: Optional[str] = Form(None),
) -> dict:
    # The real response will be an agent.schema.CaseResult.
    raise HTTPException(status_code=501, detail="not implemented yet")


@app.post("/approve/{case_id}")
def approve(case_id: str) -> dict:
    raise HTTPException(status_code=501, detail="not implemented yet")


@app.get("/cases")
def list_cases() -> List[dict]:
    return []
