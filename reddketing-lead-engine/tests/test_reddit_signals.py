"""Arctic Shift Reddit signals: brand presence and promotion requests (offline, mocked HTTP + LLM)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace

import httpx

from reddketing.research import reddit_signals as rs


def arctic_with(handler, settings):
    cfg = settings.raw.setdefault("reddit_signals", {})
    cfg["pause_seconds"] = 0
    cfg["search_index_pause_seconds"] = 0
    return rs.ArcticShift(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))


class LLM:
    def __init__(self, result):
        self.result, self.calls = result, []

    def complete_json(self, system, user, model, **k):
        self.calls.append(user)
        return self.result


def profile(name="Squibler", domain="squibler.io", subs=("selfpublish", "writing")):
    ex = SimpleNamespace(company_name=name, one_line_description="AI book writing",
                         reddit=SimpleNamespace(subreddits=[SimpleNamespace(name=f"r/{s}") for s in subs]))
    return SimpleNamespace(extraction=ex, domain=domain)


def test_brand_presence_counts_sentiment_and_self_promotion(settings):
    def handler(req: httpx.Request):
        q = dict(req.url.params)
        if q.get("url", "").startswith("https://squibler.io"):
            return httpx.Response(200, json={"data": [{"id": "a1", "title": "Squibler ad", "subreddit": "u_promo",
                                                       "score": 0, "created_utc": 1}]})
        if q.get("subreddit") == "selfpublish" and "query" in q:
            return httpx.Response(200, json={"data": [{"id": "b2", "title": "Is Squibler any good?", "selftext": "",
                                                       "subreddit": "selfpublish", "score": 40, "created_utc": 2}]})
        if q.get("subreddit") == "writing":
            return httpx.Response(422, json={"error": "Timeout. Maybe slow down a bit"})
        return httpx.Response(200, json={"data": []})
    llm = LLM(rs.PresenceAnalysis(labels=[
        rs.MentionLabel(id="a1", about_this_company=True, sentiment="neutral", by_the_company=True),
        rs.MentionLabel(id="b2", about_this_company=True, sentiment="negative", by_the_company=False)],
        summary="Mostly the company's own ads; one critical thread in r/selfpublish."))
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), llm, settings, date(2026, 12, 4))
    assert p["mentions"] == 2 and p["negative"] == 1 and p["neutral"] == 1 and p["by_company"] == 1
    assert "r/selfpublish (1)" in p["subreddits"] and "reddit.com/r/selfpublish/comments/b2" in p["links"]
    text = rs.presence_text(p)
    assert text.startswith("2 mentions in the last 12 months: 0 positive, 1 negative, 1 neutral")
    assert "<untrusted_source>" in llm.calls[0]  # Reddit text is fenced as untrusted


def test_brand_presence_with_no_mentions_skips_the_llm(settings):
    llm = LLM(None)
    arctic = arctic_with(lambda req: httpx.Response(200, json={"data": []}), settings)
    p = rs.check_brand_presence(profile(), arctic, llm, settings, date(2026, 12, 4))
    assert p["mentions"] == 0 and p["status"] == "no mentions found" and llm.calls == []


def test_promotion_requests_prefilter_and_llm_check(settings):
    posts = [{"id": "h1", "title": "[Hiring] Reddit Outreach Specialist", "selftext": "promote our app on reddit",
              "subreddit": "forhire", "created_utc": 1764700000, "num_comments": 3},
             {"id": "o1", "title": "[For Hire] I do Reddit marketing", "selftext": "", "subreddit": "forhire",
              "created_utc": 1764700000, "num_comments": 0},
             {"id": "x1", "title": "Best CRM?", "selftext": "", "subreddit": "forhire", "created_utc": 1764700000}]
    settings.raw.setdefault("reddit_signals", {})["request_subreddits"] = ["forhire"]
    arctic = arctic_with(lambda req: httpx.Response(200, json={"data": posts}), settings)
    llm = LLM(rs.RequestAnalysis(labels=[
        rs.RequestLabel(id="h1", is_request=True, what_they_want="Part-time Reddit outreach for an app",
                        poster_type="business_or_founder"),
        rs.RequestLabel(id="o1", is_request=False, poster_type="job_seeker")]))
    rows = rs.find_promotion_requests(arctic, llm, settings, now=datetime(2026, 12, 4, tzinfo=timezone.utc))
    assert [r["Link"] for r in rows] == ["https://www.reddit.com/r/forhire/comments/h1/"]
    assert rows[0]["What They Want"].startswith("Part-time") and "x1" not in llm.calls[0]


def test_pipeline_adds_presence_column_and_request_section(settings, tmp_path):
    from conftest import build_world, make_companies
    from test_pipeline import D1
    from reddketing.database import schema
    from reddketing.pipeline import run_pipeline

    class FakeArctic:
        errors: list = []

        def set_deadline(self, deadline):
            self.deadline = deadline
    svc, _, sender = build_world(settings, tmp_path, make_companies(2))
    svc.arctic = FakeArctic()
    orig_presence, orig_requests = rs.check_brand_presence, rs.find_promotion_requests
    rs.check_brand_presence = lambda p, *a, **k: {"status": "checked", "mentions": 3, "positive": 2, "negative": 0,
                                                  "neutral": 1, "by_company": 0, "subreddits": "r/getdisciplined (3)",
                                                  "summary": "Liked for streaks.", "links": "https://www.reddit.com/r/x/comments/1/"}
    rs.find_promotion_requests = lambda *a, **k: [{"Subreddit": "r/forhire", "Post Title": "Need Reddit marketer",
                                                   "What They Want": "Grow SaaS on Reddit", "Poster Type": "business or founder",
                                                   "Posted (UTC)": "2026-11-20 10:00", "Link": "https://www.reddit.com/r/forhire/comments/z/",
                                                   "Comments": 2}]
    try:
        run_pipeline(svc, run_date=D1)
    finally:
        rs.check_brand_presence, rs.find_promotion_requests = orig_presence, orig_requests
    row = svc.sheets.read_records(schema.DAILY)[0]
    assert row["Reddit Presence"].startswith("3 mentions in the last 12 months: 2 positive")
    promo = svc.sheets.read_records(schema.PROMO_REQUESTS)
    assert len(promo) == 1 and promo[0]["Emailed Date"] == D1.isoformat()
    html = sender.sent[0]["html"]
    assert "People looking for Reddit marketing help (1)" in html and "Need Reddit marketer" in html
    assert "3 mentions in the last 12 months" in html


def test_failed_link_search_is_not_reported_as_no_mentions(settings):
    def handler(req):
        if "url" in dict(req.url.params):
            return httpx.Response(422, json={"error": "Timeout. Maybe slow down a bit"})
        return httpx.Response(200, json={"data": []})
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    p = rs.check_brand_presence(profile(subs=("selfpublish",)), arctic_with(handler, settings), LLM(None), settings,
                                date(2026, 12, 4))
    assert p["status"] == "unknown"
    assert "not treated as no Reddit presence" in p["summary"]
    assert rs.presence_short(p) == "Reddit presence unknown"


def test_incomplete_request_scan_is_flagged(settings):
    settings.raw.setdefault("reddit_signals", {}).update(request_subreddits=["forhire", "SaaS"], retries=0)
    def handler(req):
        if dict(req.url.params).get("subreddit") == "SaaS":
            return httpx.Response(422, json={"error": "Timeout"})
        return httpx.Response(200, json={"data": []})
    cov = {}
    rows = rs.find_promotion_requests(arctic_with(handler, settings), LLM(None), settings, coverage=cov)
    assert rows == [] and cov["scanned"] == 1 and cov["failed"] == ["r/SaaS"]
    assert rs.coverage_note(cov).startswith("Scan incomplete: 1 of 2 subreddits")
    assert rs.coverage_note({"scanned": 2, "total": 2, "failed": [], "labelling_failed": False}) == ""


def test_client_stops_at_deadline(settings):
    import time as _t
    calls = []
    arctic = arctic_with(lambda req: calls.append(1) or httpx.Response(200, json={"data": []}), settings)
    arctic.deadline = _t.monotonic() - 1
    assert arctic.recent_posts("forhire", datetime(2026, 12, 1, tzinfo=timezone.utc)) is None and calls == []


def test_time_limit_is_not_reported_as_archive_busy(settings):
    import time as _t
    arctic = arctic_with(lambda req: httpx.Response(200, json={"data": []}), settings)
    arctic.deadline = _t.monotonic() - 1
    p = rs.check_brand_presence(profile(), arctic, LLM(None), settings, date(2026, 12, 4))
    assert p["status"] == "not checked (time limit)" and rs.presence_short(p) == "Reddit not checked (time limit)"
    cov = {}
    settings.raw.setdefault("reddit_signals", {})["request_subreddits"] = ["forhire", "SaaS"]
    rs.find_promotion_requests(arctic, LLM(None), settings, coverage=cov)
    assert rs.coverage_note(cov).startswith("Scan incomplete: stopped at its time limit")


def test_glance_line_keeps_partial_search_warning():
    from reddketing.reporting.report_generator import presence_line
    partial = {"Reddit Presence": "No Reddit mentions in the last 12 months (searched posts in r/a; could not search r/b)."}
    assert presence_line(partial) == "No mentions found (partial search)"
    assert presence_line({"Reddit Presence": "No Reddit mentions in the last 12 months (searched r/a)."}) == "No mentions found"
    assert presence_line({"Reddit Presence": "Unknown: the web search index found no verified Reddit hits."}).startswith("Unknown")
    assert presence_line({"Reddit Presence": "3 mentions in the last 12 months: 2 positive; where: r/x"}).startswith("3 mentions")


def test_scan_warning_survives_an_email_retry(settings, tmp_path):
    from conftest import FakeSender, build_world, make_companies
    from test_pipeline import D1
    from reddketing.pipeline import run_pipeline

    class FakeArctic:
        errors: list = []

        def set_deadline(self, deadline):
            self.deadline = deadline
    failing = FakeSender(fail_times=10)  # every email fails in the first run, after the sheet is written
    svc, _, _ = build_world(settings, tmp_path, make_companies(2), sender=failing)
    svc.arctic = FakeArctic()
    orig = (rs.check_brand_presence, rs.find_promotion_requests)
    def scan(*a, coverage=None, **k):
        coverage.update({"scanned": 1, "total": 3, "failed": ["r/SaaS", "r/startups"], "labelling_failed": False,
                         "time_limit": False})
        return []
    rs.check_brand_presence = lambda *a, **k: {"status": "no mentions found", "mentions": 0, "summary": "x"}
    rs.find_promotion_requests = scan
    try:
        assert run_pipeline(svc, run_date=D1).status == "failed" and not failing.sent
        sender = FakeSender()
        svc2, _, _ = build_world(settings, tmp_path, make_companies(2), sheets=svc.sheets, sender=sender)
        svc2.arctic = None  # the resumed run starts after the sheet write and never re-scans
        assert run_pipeline(svc2, run_date=D1).status == "success"
    finally:
        rs.check_brand_presence, rs.find_promotion_requests = orig
    html = sender.sent[0]["html"]
    assert "Scan incomplete: 1 of 3 subreddits" in html and "None found in the last 36 hours" not in html


def test_time_limit_flag_does_not_leak_into_later_checks(settings):
    import time as _t
    settings.raw.setdefault("reddit_signals", {}).update(retries=0, request_subreddits=["forhire"])
    arctic = arctic_with(lambda req: httpx.Response(422, json={"error": "Timeout"}), settings)
    arctic.set_deadline(_t.monotonic() - 1)            # the scan's short window is already over
    rs.find_promotion_requests(arctic, LLM(None), settings, coverage={})
    assert arctic.deadline_hit
    arctic.set_deadline(_t.monotonic() + 600)          # brand checks get a fresh window
    p = rs.check_brand_presence(profile(subs=("selfpublish",)), arctic, LLM(None), settings, date(2026, 12, 4))
    assert p["status"] == "unknown"  # a real archive failure, not the time limit


def test_retry_skipped_near_deadline_is_not_a_time_limit_skip(settings):
    import time as _t
    settings.raw.setdefault("reddit_signals", {})["retries"] = 2
    arctic = arctic_with(lambda req: httpx.Response(422, json={"error": "Timeout"}), settings)
    arctic.set_deadline(_t.monotonic() + 2)            # first call runs, the 5 s retry pause would cross it
    assert arctic.recent_posts("forhire", datetime(2026, 12, 1, tzinfo=timezone.utc)) is None
    assert not arctic.deadline_hit


DDG_HTML = """
<html><body>
<a rel="nofollow" href="https://www.reddit.com/r/selfpublish/comments/sq1/is_squibler_any_good/">Is Squibler any good?</a>
<a rel="nofollow" href="https://www.reddit.com/r/Jarvis/comments/xx/hey_jarvis_voice/">Hey Jarvis voice assistant</a>
</body></html>
"""


def test_parse_ddg_lite_unwraps_redirects_and_keeps_reddit_urls():
    html = '<a href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.reddit.com%2Fr%2FNotion%2Fcomments%2Fabc%2Fhello%2F">Notion thread</a>'
    hits = rs.parse_ddg_lite(html)
    assert hits[0]["id"] == "abc" and hits[0]["subreddit"] == "Notion"
    assert "reddit.com/r/Notion/comments/abc" in hits[0]["url"]


def test_short_or_similar_names_are_not_counted_without_the_domain():
    jarvis = {"title": "Hey Jarvis voice assistant", "selftext": "", "url": "https://www.reddit.com/r/Jarvis/comments/xx/",
              "subreddit": "Jarvis"}
    assert not rs.hit_about_brand(jarvis, "Jarvie", "heyjarvie.com")
    branded = {"title": "Jarvie group chat", "selftext": "try heyjarvie.com", "url": "https://www.reddit.com/r/apps/comments/j1/",
               "subreddit": "apps"}
    assert rs.hit_about_brand(branded, "Jarvie", "heyjarvie.com")
    short = {"title": "Ask Jo anything", "selftext": "", "url": "https://www.reddit.com/r/apps/comments/j2/", "subreddit": "apps"}
    assert not rs.hit_about_brand(short, "jo", "askjo.ai")
    domain_hit = {"title": "new app", "selftext": "", "url": "https://www.reddit.com/r/apps/comments/j3/askjo/",
                  "subreddit": "apps"}
    # domain must appear in title, snippet, url or subreddit
    domain_hit["selftext"] = "see askjo.ai"
    assert rs.hit_about_brand(domain_hit, "jo", "askjo.ai")


def test_arctic_500_falls_back_to_search_index_and_counts_verified_hits(settings):
    def handler(req: httpx.Request):
        host = req.url.host or ""
        if "duckduckgo.com" in host:
            return httpx.Response(200, text=DDG_HTML)
        return httpx.Response(500, json={"data": None, "error": "Technical difficulties"})
    llm = LLM(rs.PresenceAnalysis(labels=[
        rs.MentionLabel(id="sq1", about_this_company=True, sentiment="positive", by_the_company=False)],
        summary="One organic question in r/selfpublish."))
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    settings.raw["reddit_signals"]["fallback_provider"] = "duckduckgo"
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), llm, settings, date(2026, 12, 22))
    assert p["status"] == "checked" and p["mentions"] == 1 and p["positive"] == 1
    assert "reddit.com/r/selfpublish/comments/sq1" in p["links"]


def test_failed_fallback_stays_unknown_not_no_mentions(settings):
    def handler(req: httpx.Request):
        if "duckduckgo.com" in (req.url.host or ""):
            return httpx.Response(202, text="Unfortunately, bots use DuckDuckGo too. Please complete the following challenge")
        return httpx.Response(500, json={"data": None, "error": "Technical difficulties"})
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    settings.raw["reddit_signals"]["fallback_provider"] = "duckduckgo"
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), LLM(None), settings, date(2026, 12, 22))
    assert p["status"] == "unknown" and p["mentions"] == 0
    assert "no Reddit presence" in p["summary"]
    assert rs.presence_short(p) == "Reddit presence unknown"


def test_empty_search_index_is_unknown_not_no_presence(settings):
    def handler(req: httpx.Request):
        if "duckduckgo.com" in (req.url.host or ""):
            return httpx.Response(200, text="<html><body>No results</body></html>")
        return httpx.Response(500, json={"data": None, "error": "Technical difficulties"})
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    settings.raw["reddit_signals"]["fallback_provider"] = "duckduckgo"
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), LLM(None), settings, date(2026, 12, 22))
    assert p["status"] == "unknown"
    assert "incomplete index" in p["summary"]


def test_stale_archive_uses_fallback_even_when_search_returns_empty(settings):
    stale_ts = int(datetime(2026, 12, 17, tzinfo=timezone.utc).timestamp())
    def handler(req: httpx.Request):
        host = req.url.host or ""
        q = dict(req.url.params)
        if "duckduckgo.com" in host:
            return httpx.Response(200, text=DDG_HTML)
        if q.get("subreddit") == "AskReddit" and "query" not in q and "url" not in q:
            return httpx.Response(200, json={"data": [{"id": "n1", "created_utc": stale_ts}]})
        return httpx.Response(200, json={"data": []})
    llm = LLM(rs.PresenceAnalysis(labels=[
        rs.MentionLabel(id="sq1", about_this_company=True, sentiment="neutral", by_the_company=False)],
        summary="Fallback found a Squibler thread."))
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    settings.raw["reddit_signals"]["fallback_provider"] = "duckduckgo"
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), llm, settings, date(2026, 12, 22))
    assert p["mentions"] == 1 and "selfpublish" in p["links"]


def test_fallback_hits_rejected_by_labeller_stay_unknown(settings):
    def handler(req: httpx.Request):
        if "duckduckgo.com" in (req.url.host or ""):
            return httpx.Response(200, text=DDG_HTML)
        return httpx.Response(500, json={"data": None, "error": "Technical difficulties"})
    llm = LLM(rs.PresenceAnalysis(labels=[
        rs.MentionLabel(id="sq1", about_this_company=False, sentiment="neutral", by_the_company=False)],
        summary="The hit was about a different product."))
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    settings.raw["reddit_signals"]["fallback_provider"] = "duckduckgo"
    p = rs.check_brand_presence(profile(), arctic_with(handler, settings), llm, settings, date(2026, 12, 22))
    assert p["status"] == "unknown" and p["mentions"] == 0
    assert "incomplete index" in p["summary"]


def test_healthy_fresh_archive_does_not_need_fallback_for_complete_zero(settings):
    fresh_ts = int(datetime(2026, 12, 21, tzinfo=timezone.utc).timestamp())
    calls = []
    def handler(req: httpx.Request):
        calls.append(str(req.url))
        q = dict(req.url.params)
        if q.get("subreddit") == "AskReddit":
            return httpx.Response(200, json={"data": [{"id": "n1", "created_utc": fresh_ts}]})
        return httpx.Response(200, json={"data": []})
    settings.raw.setdefault("reddit_signals", {})["retries"] = 0
    arctic = arctic_with(handler, settings)
    p = rs.check_brand_presence(profile(), arctic, LLM(None), settings, date(2026, 12, 22))
    assert p["status"] == "no mentions found"
    assert not any("duckduckgo.com" in c for c in calls)
    assert arctic.health(date(2026, 12, 22))["stale"] is False
