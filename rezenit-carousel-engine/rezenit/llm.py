"""LLM client for the Gemini API (Google AI Studio), via its OpenAI-compatible endpoint.

* Per-task model chains (write / review / annotate) from config/settings.yaml. On overload (503),
  quota/rate limits (429 — free-tier quotas are per model), timeouts or an unusable response,
  the next model in the chain is tried.
* A daily request cap protects the free-tier quota (shared with anything else using the same key);
  when it is reached the engine fills remaining slots from the reserve library.
* JSON-mode responses, parsed tolerantly (code fences, leading prose).
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .config import env
from .util.http import HttpError, backoff_delay, request
from .util.log import get_logger

log = get_logger("llm")
URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/openai/models"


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
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
        end = max(text.rfind("}"), text.rfind("]"))
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1], strict=False)
        raise


def _today() -> str:
    """The Gemini free-tier quota day: it resets at midnight US Pacific time."""
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


USAGE_KEY = "gemini_pt"   # request counter keyed by the Pacific quota day


class LLMClient:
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

    # ------------------------------------------------------------------ budget
    def requests_today(self) -> int:
        return self.store.usage(USAGE_KEY, _today()) if self.store is not None else 0

    def _check_budget(self) -> None:
        if self.store is not None and self.requests_today() >= int(self.cfg.get("daily_call_budget", 80)):
            raise LLMBudgetExceeded("daily Gemini request cap reached")

    def _record(self) -> None:
        """Count requests the API actually processed (success or 429). 503 'overloaded' replies are not quota."""
        if self.store is not None:
            self.store.bump_usage(USAGE_KEY, _today())

    # ------------------------------------------------------------------ calls
    def models_for(self, task: str) -> list[str]:
        models = (self.cfg.get("models") or {}).get(task) or (self.cfg.get("models") or {}).get("write") or []
        if not models:
            raise LLMError(f"no Gemini models configured for task '{task}'")
        return list(models)

    def complete_json(self, system: str, user: str, temperature: float | None = None, max_tokens: int = 16000,
                      task: str = "write"):
        if not self.key:
            raise LLMError("GEMINI_API_KEY not set")
        errors: list[str] = []
        for model in self.models_for(task):
            use_json_mode = True
            for attempt in range(int(self.cfg.get("max_retries_per_model", 2))):
                self._check_budget()
                body = {"model": model, "max_tokens": max_tokens,
                        "temperature": self.cfg.get("temperature", 0.9) if temperature is None else temperature,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
                if use_json_mode:
                    body["response_format"] = {"type": "json_object"}
                try:
                    self.calls += 1
                    resp = request("POST", URL, json=body, retries=0, timeout=self.cfg.get("timeout_seconds", 240),
                                   headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
                    data = resp.json()
                    if isinstance(data, list):
                        data = data[0]
                    if data.get("error"):
                        raise LLMError(f"API error: {str(data['error'])[:160]}")
                    self._record()
                    choice = data["choices"][0]
                    content = (choice.get("message") or {}).get("content") or ""
                    if choice.get("finish_reason") == "length":
                        raise LLMError("response truncated (max_tokens)")
                    parsed = parse_json(content)
                    self.model_used = model
                    self.model_counts[model] = self.model_counts.get(model, 0) + 1
                    log.info("Gemini answered with %s%s (requests today: %d)", model,
                             f" after fallbacks: {'; '.join(errors[-4:])}" if errors else "", self.requests_today())
                    return parsed
                except HttpError as exc:
                    label = f"{model}: HTTP {exc.status}"
                    errors.append(label)
                    self.failures[label] = self.failures.get(label, 0) + 1
                    log.warning("Gemini %s returned HTTP %s (attempt %d)", model, exc.status, attempt + 1)
                    if exc.status in (401, 403):
                        raise LLMError(f"Gemini rejected the API key ({exc.status}): check GEMINI_API_KEY") from exc
                    if exc.status == 429:
                        self._record()       # rate-limited requests count toward quota
                        break                # free-tier quota is per model → try the next model now
                    if exc.status == 400 and use_json_mode and "response" in (exc.body or "").lower() \
                            and "format" in (exc.body or "").lower():
                        use_json_mode = False
                        continue
                    if exc.status in (400, 404):
                        break                # this model can't serve the request → next model
                    time.sleep(backoff_delay(attempt, base=4))   # 408/5xx: back off, retry, then next model
                except (LLMError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                    label = f"{model}: {exc.__class__.__name__}"
                    errors.append(f"{label}: {str(exc)[:120]}")
                    self.failures[label] = self.failures.get(label, 0) + 1
                    log.warning("Gemini %s gave an unusable response: %s", model, str(exc)[:120])
                    time.sleep(2)
        raise LLMError("all Gemini models failed: " + " | ".join(errors[-8:]))

    def list_models(self) -> list[str]:
        """Free call (no generation quota used): verifies the key and lists available models."""
        if not self.key:
            raise LLMError("GEMINI_API_KEY not set")
        try:
            data = request("GET", MODELS_URL, headers={"Authorization": f"Bearer {self.key}"}, retries=2).json()
        except HttpError as exc:
            raise LLMError(f"Gemini key check failed: HTTP {exc.status}") from exc
        return [m["id"].replace("models/", "") for m in data.get("data", [])]
