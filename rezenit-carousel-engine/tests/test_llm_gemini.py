"""Gemini client behaviour with simulated HTTP responses (no network, no quota used)."""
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


def ok(content):
    return Resp({"choices": [{"message": {"content": content}, "finish_reason": "stop"}]})


@pytest.fixture
def client(isolated_env, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test")
    monkeypatch.setattr(llm_mod.time, "sleep", lambda s: None)
    return LLMClient(isolated_env, Store(tmp_path / "e.sqlite"))


def script(monkeypatch, responses):
    sent = []

    def fake_request(method, url, **kw):
        sent.append({"url": url, "body": kw.get("json"), "headers": kw.get("headers")})
        r = responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(llm_mod, "request", fake_request)
    return sent


def test_request_format(client, monkeypatch):
    sent = script(monkeypatch, [ok('{"carousels": []}')])
    assert client.complete_json("sys", "user", task="write") == {"carousels": []}
    req = sent[0]
    assert req["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer AIza-test"
    assert req["body"]["model"] == "gemini-3.8-flash"
    assert req["body"]["response_format"] == {"type": "json_object"}
    assert client.requests_today() == 1 and client.model_counts == {"gemini-3.8-flash": 1}


def test_each_task_uses_its_own_chain(client, monkeypatch):
    sent = script(monkeypatch, [ok("{}"), ok("{}")])
    client.complete_json("s", "u", task="annotate")
    client.complete_json("s", "u", task="review")
    assert [r["body"]["model"] for r in sent] == ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


def test_overload_retries_then_falls_back(client, monkeypatch):
    sent = script(monkeypatch, [HttpError("x", 503), HttpError("x", 503), ok('{"a": 1}')])
    assert client.complete_json("s", "u") == {"a": 1}
    assert [r["body"]["model"] for r in sent] == ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3-flash-preview"]
    assert client.requests_today() == 1          # 503s are not counted as quota


def test_quota_error_moves_to_next_model_immediately(client, monkeypatch):
    sent = script(monkeypatch, [HttpError("x", 429), ok('{"b": 2}')])
    assert client.complete_json("s", "u") == {"b": 2}
    assert [r["body"]["model"] for r in sent] == ["gemini-3.8-flash", "gemini-3-flash-preview"]
    assert client.requests_today() == 2          # the 429 counts toward quota


def test_daily_request_cap(client, monkeypatch, isolated_env):
    isolated_env.raw["llm"]["daily_call_budget"] = 2
    script(monkeypatch, [ok("{}"), ok("{}")])
    client.complete_json("s", "u")
    client.complete_json("s", "u")
    with pytest.raises(LLMBudgetExceeded, match="request cap"):
        client.complete_json("s", "u")


def test_bad_key(client, monkeypatch):
    script(monkeypatch, [HttpError("x", 401)])
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        client.complete_json("s", "u")


def test_all_models_failing_raises(client, monkeypatch):
    script(monkeypatch, [HttpError("x", 404)] * 6)
    with pytest.raises(LLMError, match="all Gemini models failed"):
        client.complete_json("s", "u")


def test_error_inside_200_and_fenced_json(client, monkeypatch):
    script(monkeypatch, [Resp([{"error": {"code": 500}}]), ok('Here:\n```json\n{"x": 2}\n```')])
    assert client.complete_json("s", "u") == {"x": 2}


def test_missing_key(isolated_env, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    c = LLMClient(isolated_env)
    assert not c.available()
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        c.complete_json("s", "u")


def test_list_models_is_free(client, monkeypatch):
    sent = script(monkeypatch, [Resp({"data": [{"id": "models/gemini-3.8-flash"}, {"id": "models/gemini-3.5-flash-lite"}]})])
    assert client.list_models() == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    assert sent[0]["url"].endswith("/openai/models") and sent[0]["body"] is None
