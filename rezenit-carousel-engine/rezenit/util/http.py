"""HTTP with retries, exponential backoff and rate-limit awareness."""
from __future__ import annotations

import random
import time
from typing import Any

import requests

from .log import get_logger

log = get_logger("http")

RETRY_STATUSES = {408, 425, 429, 500, 502, 503, 504}
USER_AGENT = "rezenit-carousel-engine/1.0 (+https://www.rezenit.com/)"


class HttpError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def backoff_delay(attempt: int, base: float = 1.5, cap: float = 60.0) -> float:
    return min(cap, base * (2 ** attempt)) * (0.75 + random.random() * 0.5)


def request(method: str, url: str, *, retries: int = 4, timeout: float = 45,
            retry_on: set[int] | None = None, sleep=time.sleep, session: Any = None,
            **kwargs) -> requests.Response:
    """Send a request, retrying transient failures. Raises HttpError on final failure."""
    retry_on = RETRY_STATUSES if retry_on is None else retry_on
    headers = {"User-Agent": USER_AGENT, **(kwargs.pop("headers", None) or {})}
    caller = session or requests
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = caller.request(method, url, headers=headers, timeout=timeout, **kwargs)
        except requests.RequestException as exc:  # network failure
            last_exc = exc
            if attempt >= retries:
                break
            delay = backoff_delay(attempt)
            log.warning("network error %s %s (%s); retry in %.1fs", method, _short(url), exc.__class__.__name__, delay)
            sleep(delay)
            continue
        if resp.status_code in retry_on and attempt < retries:
            retry_after = resp.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.isdigit() else backoff_delay(attempt)
            log.warning("HTTP %s from %s; retry %d/%d in %.1fs", resp.status_code, _short(url), attempt + 1, retries, delay)
            sleep(min(delay, 120))
            continue
        if resp.status_code >= 400:
            raise HttpError(f"HTTP {resp.status_code} from {_short(url)}", resp.status_code, resp.text[:2000])
        return resp
    raise HttpError(f"request failed after {retries + 1} attempts: {_short(url)} ({last_exc})")


def _short(url: str) -> str:
    return url.split("?")[0][:120]
