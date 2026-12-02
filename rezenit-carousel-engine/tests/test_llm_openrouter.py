"""OpenRouter client behaviour with simulated HTTP responses (no network, no credits spent)."""
import json

import pytest

from rezenit import llm as llm_mod
from rezenit.llm import LLMBudgetExceeded, LLMClient, LLMError
from rezenit.store.db import Store
from rezenit.util.http import HttpError


class Resp:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


def ok(content, cost=0.01):
    return Resp({"choices": [{"message": {"content": content}, "finish_reason": "stop"}], "usage": {"cost": cost}})


@pytest.fixture
def client(isolated_env, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(llm_mod.time, "sleep", lambda s: None)
    return LLMClient(isolated_env, Store(tmp_path / "e.sqlite"))


def script(monkeypatch, responses):
    """responses: list of Resp or HttpError, consumed in order; records each request body."""
    sent = []

    def fake_request(method, url, **kw):
        sent.append({"url": url, "body": kw.get("json"), "headers": kw.get("headers")})
        r = responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(llm_mod, "request", fake_request)
    return sent


def test_request_format_and_cost_tracking(client, monkeypatch):
    sent = script(monkeypatch, [ok('{"carousels": []}', cost=0.0421)])
    out = client.complete_json("sys", "user", task="write")
    assert out == {"carousels": []}
    req = sent[0]
    assert req["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer sk-or-test"
    assert req["body"]["model"] == "anthropic/claude-sonnet-5.5"
    assert req["body"]["response_format"] == {"type": "json_object"}
    assert req["body"]["usage"] == {"include": True}
    assert abs(client.spent_today() - 0.0421) < 1e-9
    assert client.model_counts == {"anthropic/claude-sonnet-5.5": 1}


def test_each_task_uses_its_own_model_chain(client, monkeypatch):
    sent = script(monkeypatch, [ok("{}"), ok("{}")])
    client.complete_json("s", "u", task="annotate")
    client.complete_json("s", "u", task="review")
    assert [r["body"]["model"] for r in sent] == ["anthropic/claude-haiku-5.5", "anthropic/claude-sonnet-5.5"]


def test_overload_falls_back_to_next_model(client, monkeypatch):
    sent = script(monkeypatch, [HttpError("x", 503), HttpError("x", 429), ok('{"a": 1}')])
    assert client.complete_json("s", "u", task="write") == {"a": 1}
    assert [r["body"]["model"] for r in sent] == ["anthropic/claude-sonnet-5.5", "anthropic/claude-sonnet-5.5",
                                                  "openai/gpt-6.1-terra"]


def test_out_of_credits_tries_cheaper_models_then_stops(client, monkeypatch):
    # Sonnet and Terra can't be afforded, Haiku can.
    sent = script(monkeypatch, [HttpError("x", 402), HttpError("x", 402), ok('{"cheap": true}')])
    assert client.complete_json("s", "u") == {"cheap": True}
    assert [r["body"]["model"] for r in sent] == ["anthropic/claude-sonnet-5.5", "openai/gpt-6.1-terra",
                                                  "anthropic/claude-haiku-5.5"]
    sent = script(monkeypatch, [HttpError("x", 402)] * 3)
    with pytest.raises(LLMBudgetExceeded, match="out of credits"):
        client.complete_json("s", "u")
    assert len(sent) == 3


def test_account_credits_parsed(client, monkeypatch):
    sent = script(monkeypatch, [Resp({"data": {"total_credits": 20.0, "total_usage": 19.6}})])
    c = client.account_credits()
    assert c["total_credits"] - c["total_usage"] < 1 and sent[0]["url"].endswith("/api/v1/credits")


def test_bad_key_is_reported_clearly(client, monkeypatch):
    script(monkeypatch, [HttpError("x", 401)])
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        client.complete_json("s", "u")


def test_daily_spend_cap_blocks_further_calls(client, monkeypatch, isolated_env):
    isolated_env.raw["llm"]["daily_spend_cap_usd"] = 0.05
    script(monkeypatch, [ok("{}", cost=0.04), ok("{}", cost=0.04)])
    client.complete_json("s", "u")
    client.complete_json("s", "u")                      # spent 0.08 ≥ cap after this
    with pytest.raises(LLMBudgetExceeded, match="spend cap"):
        client.complete_json("s", "u")


def test_retries_without_json_mode_if_model_rejects_it(client, monkeypatch):
    sent = script(monkeypatch, [HttpError("x", 400, '{"error": "response_format not supported"}'), ok('{"ok": true}')])
    assert client.complete_json("s", "u") == {"ok": True}
    assert "response_format" in sent[0]["body"] and "response_format" not in sent[1]["body"]


def test_provider_error_inside_200_and_fenced_json(client, monkeypatch):
    script(monkeypatch, [Resp({"error": {"message": "upstream timeout"}}), ok('Sure!\n```json\n{"x": 2}\n```')])
    assert client.complete_json("s", "u") == {"x": 2}


def test_missing_key(isolated_env, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    c = LLMClient(isolated_env)
    assert not c.available()
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        c.complete_json("s", "u")


def test_key_info_is_free_and_parsed(client, monkeypatch):
    sent = script(monkeypatch, [Resp({"data": {"limit": 50.0, "usage": 12.5}})])
    assert client.key_info() == {"limit": 50.0, "usage": 12.5}
    assert sent[0]["url"].endswith("/api/v1/key") and sent[0]["body"] is None
    json.dumps(sent)  # serialisable
