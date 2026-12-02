"""Shared helpers for SIE calls: retry on transient network errors, optional disk cache."""
import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from sie_sdk import SIEConnectionError

from agent.config import cache_enabled

T = TypeVar("T")

# Only these are retried: DNS failures ("getaddrinfo failed"), connection errors and timeouts.
# The SDK raises SIEConnectionError for all of them. Request, model and server errors are never retried.
TRANSIENT_ERRORS: tuple[type[BaseException], ...] = (SIEConnectionError,)
BACKOFF_S = (1.0, 2.0)
CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache" / "sie"


def with_retry(fn: Callable[[], T], attempts: int = 3, sleep: Callable[[float], None] = time.sleep) -> T:
    """Call fn, retrying up to `attempts` times total, only on transient network errors."""
    for attempt in range(attempts):
        try:
            return fn()
        except TRANSIENT_ERRORS:
            if attempt == attempts - 1:
                raise
            sleep(BACKOFF_S[min(attempt, len(BACKOFF_S) - 1)])
    raise AssertionError("unreachable")


def _cache_path(model: str, payload: bytes) -> Path:
    digest = hashlib.sha256(model.encode("utf-8") + b"\0" + payload).hexdigest()
    return CACHE_DIR / f"{digest}.json"


def cached_text(model: str, payload: bytes, fn: Callable[[], str]) -> str:
    """Return fn() (a string), using the disk cache only when SIE_CACHE=1. Errors are never cached."""
    if not cache_enabled():
        return fn()
    path = _cache_path(model, payload)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))["text"]
    text = fn()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"model": model, "text": text}, ensure_ascii=False), encoding="utf-8")
    return text
