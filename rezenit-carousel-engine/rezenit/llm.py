"""LLM client for OpenRouter (https://openrouter.ai), OpenAI-compatible chat completions.

* Per-task model chains (write / review / annotate) from config/settings.yaml; on overload,
  rate limits or a bad response the next model in the chain is tried.
* Spend protection: every response's reported cost (OpenRouter usage accounting) is added to
  a daily total in the state DB; when `daily_spend_cap_usd` is reached, calls stop and the
  engine fills remaining slots from the reserve library. A request-count cap backs this up.
* JSON-mode responses, parsed tolerantly (code fences, leading prose).
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

from .config import env
from .util.http import HttpError, backoff_delay, request
from .util.log import get_logger

log = get_logger("llm")
URL = "https://openrouter.ai/api/v1/chat/completions"
KEY_URL = "https://openrouter.ai/api/v1/key"
SPEND_UNIT = 1_000_000          # spend is stored as integer micro-dollars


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


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class LLMClient:
    def __init__(self, settings, store=None):
        self.cfg = settings.section("llm")
        self.store = store
        self.key = env("OPENROUTER_API_KEY")
        self.calls = 0
        self.spent_usd = 0.0
        self.model_used: str | None = None
        self.model_counts: dict[str, int] = {}      # model → successful responses (reported per batch)
        self.failures: dict[str, int] = {}          # "model: HTTP 503" → count

    def available(self) -> bool:
        return bool(self.key)

    # ------------------------------------------------------------------ budgets
    def spent_today(self) -> float:
        if self.store is None:
            return self.spent_usd
        return self.store.usage("openrouter_usd_micro", _today()) / SPEND_UNIT

    def _check_budget(self) -> None:
        cap = float(self.cfg.get("daily_spend_cap_usd", 2.0))
        if self.spent_today() >= cap:
            raise LLMBudgetExceeded(f"daily OpenRouter spend cap of ${cap:.2f} reached")
        if self.store is not None and self.store.usage("openrouter_requests", _today()) >= int(self.cfg.get("daily_call_budget", 120)):
            raise LLMBudgetExceeded("daily OpenRouter request cap reached")

    def _record(self, cost: float | None) -> None:
        cost = float(cost or 0)
        self.spent_usd += cost
        if self.store is not None:
            day = _today()
            self.store.bump_usage("openrouter_requests", day)
            if cost:
                self.store.bump_usage("openrouter_usd_micro", day, int(round(cost * SPEND_UNIT)))

    # ------------------------------------------------------------------ calls
    def models_for(self, task: str) -> list[str]:
        models = (self.cfg.get("models") or {}).get(task) or (self.cfg.get("models") or {}).get("write") or []
        if not models:
            raise LLMError(f"no OpenRouter models configured for task '{task}'")
        return list(models)

    def complete_json(self, system: str, user: str, temperature: float | None = None, max_tokens: int = 16000,
                      task: str = "write"):
        if not self.key:
            raise LLMError("OPENROUTER_API_KEY not set")
        errors: list[str] = []
        out_of_credit: list[str] = []
        for model in self.models_for(task):
            use_json_mode = True
            for attempt in range(int(self.cfg.get("max_retries_per_model", 2))):
                self._check_budget()
                body = {"model": model, "max_tokens": max_tokens,
                        "temperature": self.cfg.get("temperature", 0.9) if temperature is None else temperature,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                        "usage": {"include": True}}
                if use_json_mode:
                    body["response_format"] = {"type": "json_object"}
                try:
                    self.calls += 1
                    resp = request("POST", URL, json=body, retries=0, timeout=self.cfg.get("timeout_seconds", 240),
                                   headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                                            "HTTP-Referer": "https://www.rezenit.com", "X-Title": "Rezenit Carousel Engine"})
                    data = resp.json()
                    if data.get("error"):   # OpenRouter can return 200 with an error object from the upstream provider
                        raise LLMError(f"provider error: {str(data['error'])[:160]}")
                    self._record((data.get("usage") or {}).get("cost"))
                    choice = data["choices"][0]
                    content = (choice.get("message") or {}).get("content") or ""
                    if choice.get("finish_reason") == "length":
                        raise LLMError("response truncated (max_tokens)")
                    parsed = parse_json(content)
                    self.model_used = model
                    self.model_counts[model] = self.model_counts.get(model, 0) + 1
                    log.info("LLM answered with %s%s (spent today: $%.3f)", model,
                             f" after fallbacks: {'; '.join(errors[-4:])}" if errors else "", self.spent_today())
                    return parsed
                except HttpError as exc:
                    label = f"{model}: HTTP {exc.status}"
                    errors.append(label)
                    self.failures[label] = self.failures.get(label, 0) + 1
                    log.warning("OpenRouter %s returned HTTP %s (attempt %d)", model, exc.status, attempt + 1)
                    if exc.status == 401:
                        raise LLMError("OpenRouter rejected the API key (401): check OPENROUTER_API_KEY") from exc
                    if exc.status == 402:
                        # The balance can't cover this model's maximum possible cost; a cheaper model may still fit.
                        out_of_credit.append(model)
                        break
                    if exc.status == 400 and use_json_mode and "response_format" in (exc.body or ""):
                        use_json_mode = False       # model doesn't support JSON mode: retry without it
                        continue
                    if exc.status in (400, 403, 404):
                        break                       # this model can't serve the request → next model
                    time.sleep(backoff_delay(attempt, base=4))   # 408/429/5xx: back off, retry, then next model
                except (LLMError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                    if isinstance(exc, LLMBudgetExceeded):
                        raise
                    label = f"{model}: {exc.__class__.__name__}"
                    errors.append(f"{label}: {str(exc)[:120]}")
                    self.failures[label] = self.failures.get(label, 0) + 1
                    log.warning("OpenRouter %s gave an unusable response: %s", model, str(exc)[:120])
                    time.sleep(2)
        if out_of_credit and len(out_of_credit) == len(self.models_for(task)):
            raise LLMBudgetExceeded("OpenRouter account is out of credits (402) for every configured model: add credits "
                                    "at https://openrouter.ai/settings/credits")
        raise LLMError("all OpenRouter models failed: " + " | ".join(errors[-8:]))

    def account_credits(self) -> dict:
        """Account balance (all keys share it): total purchased and total used, in USD. Free call."""
        if not self.key:
            raise LLMError("OPENROUTER_API_KEY not set")
        try:
            return request("GET", "https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {self.key}"},
                           retries=2).json().get("data", {})
        except HttpError as exc:
            raise LLMError(f"OpenRouter credits check failed: HTTP {exc.status}") from exc

    def key_info(self) -> dict:
        """Free call: credit limit/usage for the key (no tokens spent)."""
        if not self.key:
            raise LLMError("OPENROUTER_API_KEY not set")
        try:
            return request("GET", KEY_URL, headers={"Authorization": f"Bearer {self.key}"}, retries=2).json().get("data", {})
        except HttpError as exc:
            raise LLMError(f"OpenRouter key check failed: HTTP {exc.status}") from exc
