"""Gemini client via Google's OpenAI-compatible endpoint, with model fallback,
retries, JSON-mode parsing and a daily call budget (free-tier protection)."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

from .config import env
from .util.http import HttpError, backoff_delay, request
from .util.log import get_logger

log = get_logger("llm")
URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


class LLMError(RuntimeError):
    pass


class LLMBudgetExceeded(LLMError):
    pass


def parse_json(text: str):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
        end = max(text.rfind("}"), text.rfind("]"))
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


class GeminiClient:
    def __init__(self, settings, store=None):
        self.cfg = settings.section("llm")
        self.store = store
        self.key = env("GEMINI_API_KEY")
        self.calls = 0
        self.model_used: str | None = None
        self.model_counts: dict[str, int] = {}      # model → successful responses (reported per batch)
        self.failures: dict[str, int] = {}          # "model: HTTP 503" → count

    def available(self) -> bool:
        return bool(self.key)

    def _budget_ok(self) -> bool:
        if self.store is None:
            return True
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return self.store.usage("gemini", day) < int(self.cfg.get("daily_call_budget", 60))

    def _bump_store(self) -> None:
        """Count requests the API actually processed (success/429). 503 'overloaded' replies are not quota."""
        if self.store is not None:
            self.store.bump_usage("gemini", datetime.now(timezone.utc).strftime("%Y-%m-%d"))

    def complete_json(self, system: str, user: str, temperature: float | None = None, max_tokens: int = 16000):
        if not self.key:
            raise LLMError("GEMINI_API_KEY not set")
        errors = []
        for model in self.cfg.get("models", []):
            for attempt in range(int(self.cfg.get("max_retries_per_model", 2))):
                if not self._budget_ok():
                    raise LLMBudgetExceeded("daily Gemini call budget reached")
                body = {"model": model, "temperature": self.cfg.get("temperature", 0.9) if temperature is None else temperature,
                        "max_tokens": max_tokens, "response_format": {"type": "json_object"},
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
                try:
                    self.calls += 1
                    resp = request("POST", URL, json=body, retries=0, timeout=self.cfg.get("timeout_seconds", 180),
                                   headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
                    data = resp.json()
                    if isinstance(data, list):
                        data = data[0]
                    choice = data["choices"][0]
                    content = choice["message"].get("content") or ""
                    if choice.get("finish_reason") == "length":
                        raise LLMError("response truncated (max_tokens)")
                    self.model_used = model
                    self.model_counts[model] = self.model_counts.get(model, 0) + 1
                    if errors:
                        log.info("Gemini answered with %s after fallbacks: %s", model, "; ".join(errors[-4:]))
                    else:
                        log.info("Gemini answered with %s", model)
                    self._bump_store()
                    return parse_json(content)
                except HttpError as exc:
                    errors.append(f"{model}: HTTP {exc.status}")
                    self.failures[f"{model}: HTTP {exc.status}"] = self.failures.get(f"{model}: HTTP {exc.status}", 0) + 1
                    log.warning("Gemini %s returned HTTP %s (attempt %d)", model, exc.status, attempt + 1)
                    if exc.status == 429:
                        self._bump_store()   # rate-limited requests still count toward quota
                    if exc.status in (400, 401, 403):
                        if exc.status in (401, 403):
                            raise LLMError(f"Gemini auth failed ({exc.status}): check GEMINI_API_KEY") from exc
                        break  # bad request for this model → next model
                    if exc.status == 404:
                        break
                    time.sleep(backoff_delay(attempt, base=4))
                except (LLMError, json.JSONDecodeError, KeyError, IndexError) as exc:
                    errors.append(f"{model}: {exc.__class__.__name__}: {str(exc)[:120]}")
                    log.warning("Gemini %s gave an unusable response: %s", model, str(exc)[:120])
                    time.sleep(2)
        raise LLMError("all Gemini models failed: " + " | ".join(errors[-8:]))
