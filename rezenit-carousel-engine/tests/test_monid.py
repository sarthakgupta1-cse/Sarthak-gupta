"""Monid free-tools adapter: parallel hub, daily budget, 404 handling, polling, normalisation (no network)."""
from rezenit.research.adapters import monid
from rezenit.research.adapters.monid import MonidAdapter, MonidHub, to_items
from rezenit.research.refresh import build_adapters
from rezenit.store.db import Store

TIKTOK = [{"id": "1", "url": "https://www.tiktok.com/@a/video/1", "author": {"handle": "a"}, "text": "Day 30 nofap\nwhat changed",
           "likes": 900, "comments": 40, "shares": 5, "views": 20000, "postedAt": "2026-12-07T10:00:00Z"},
          {"id": "2", "url": "https://www.tiktok.com/@b/video/2", "author": {"handle": "b"}, "text": "urges at night",
           "likes": 100, "comments": 10, "views": 3000, "postedAt": "2026-12-08T10:00:00Z"},
          {"id": "3", "text": "no url, dropped"}]


def fake_runner(calls):
    def run(platform, body):
        calls.append((platform, body))
        if platform == "instagram" and body["handle"] != "startritenow":
            return 404, []
        if platform == "tiktok":
            return 200, TIKTOK
        return 200, [{"url": f"https://example.com/{platform}/{body.get('query') or body.get('handle')}",
                      "title": "A post", "likes": 3, "comments": 1, "postedAt": None, "subreddit": "NoFap" if platform == "reddit" else None}]
    return run


def test_hub_runs_planned_calls_once_and_feeds_every_platform(isolated_env, tmp_path, monkeypatch):
    monkeypatch.setenv("MONID_API_KEY", "k")
    calls = []
    store = Store(tmp_path / "r.sqlite")
    hub = MonidHub(isolated_env, store, run_index=0, runner=fake_runner(calls))
    results = {p: MonidAdapter(isolated_env, store, hub, p).collect() for p in monid.ENDPOINTS}
    per_run = isolated_env.research["monid"]["per_run"]
    assert len(calls) == sum(per_run.values())                      # one shared batch, not one per adapter
    assert results["tiktok"].status == "ok" and len(results["tiktok"].items) == 2 * per_run["tiktok"]
    tk = results["tiktok"].items[0]
    assert tk.access_method == "monid_free_api" and tk.metrics["likes"] == 900 and tk.age_hours is not None
    assert all(b.get("postedWithin") for p, b in calls if p in ("tiktok", "reddit"))
    assert results["reddit"].items[0].community == "r/NoFap"
    assert results["instagram"].status in ("ok", "limited")       # 404 handles are not errors
    assert not any("porn" in str(b).lower() for _, b in calls)     # Monid filters these; never planned


def test_daily_budget_caps_calls(isolated_env, tmp_path, monkeypatch):
    monkeypatch.setenv("MONID_API_KEY", "k")
    isolated_env.research["monid"]["daily_call_budget"] = 12
    store = Store(tmp_path / "r.sqlite")
    calls = []
    MonidHub(isolated_env, store, 0, runner=fake_runner(calls)).fetch()
    hub2 = MonidHub(isolated_env, store, 1, runner=fake_runner(calls))
    hub2.fetch()
    assert len(calls) == 12 and "budget" in hub2.notes


def test_skipped_without_key_and_rotates_queries(isolated_env, tmp_path):
    store = Store(tmp_path / "r.sqlite")
    hub = MonidHub(isolated_env, store, 0, runner=lambda *a: (_ for _ in ()).throw(AssertionError("no calls")))
    assert MonidAdapter(isolated_env, store, hub, "tiktok").collect().status == "skipped"
    q0 = [b for _, b, _ in MonidHub(isolated_env, store, 0).plan()]
    q1 = [b for _, b, _ in MonidHub(isolated_env, store, 1).plan()]
    assert q0 != q1
    assert sum(1 for a in build_adapters(isolated_env, store, None, 0) if a.access_method == "monid_free_api") == 4


def test_polls_running_runs_and_refuses_paid(isolated_env, tmp_path, monkeypatch):
    monkeypatch.setenv("MONID_API_KEY", "k")
    replies = [{"runId": "R1", "status": "RUNNING"},
               {"runId": "R1", "status": "COMPLETED", "providerResponse": {"httpStatus": 200},
                "price": {"amount": {"value": 0}}, "output": {"videos": TIKTOK}}]
    seen = []

    class Resp:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    def fake_request(method, url, **kw):
        seen.append((method, url))
        return Resp(replies.pop(0))

    monkeypatch.setattr(monid, "request", fake_request)
    hub = MonidHub(isolated_env, Store(tmp_path / "r.sqlite"), sleep=lambda s: None)
    status, recs = hub._call("tiktok", {"query": "nofap"})
    assert status == 200 and len(recs) == 3 and seen[1] == ("GET", "https://api.monid.ai/v1/runs/R1")
    replies[:] = [{"status": "COMPLETED", "providerResponse": {"httpStatus": 200}, "price": {"amount": {"value": 5}}, "output": []}]
    try:
        hub._call("tiktok", {"query": "nofap"})
        raise AssertionError("paid endpoint must be refused")
    except RuntimeError as exc:
        assert "no longer free" in str(exc)


def test_to_items_relative_engagement():
    items = to_items("tiktok", TIKTOK, "nofap")
    assert len(items) == 2 and items[0].metadata["relative_engagement"] > items[1].metadata["relative_engagement"]
    assert items[0].title == "Day 30 nofap" and items[0].community == "@a"
