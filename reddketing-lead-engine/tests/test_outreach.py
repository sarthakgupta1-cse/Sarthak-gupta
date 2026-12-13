from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import httpx

from reddketing.database import schema
from reddketing.research import outreach as o
from reddketing.research import reddit_signals as rs


def arctic(handler, settings):
    settings.raw.setdefault("reddit_signals", {})["pause_seconds"] = 0
    return rs.ArcticShift(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))


def lead(subs=("productivity", "getdisciplined"), competitors=("Streaks", "Loop")):
    ex = SimpleNamespace(company_name="Habitify", competitors=list(competitors),
                         reddit=SimpleNamespace(subreddits=[SimpleNamespace(name=f"r/{s}") for s in subs]))
    return SimpleNamespace(extraction=ex, domain="habitify.me")


def test_removed_columns_never_in_visible_tabs():
    for tab, cols in schema.COLUMNS.items():
        if tab not in schema.HIDDEN_TABS:
            assert not set(cols) & schema.REMOVED_COLUMNS, tab
    assert schema.COLUMNS[schema.DAILY][-1] == schema.COLUMNS[schema.FUNDED][-1] == "Outreach Message"


def test_facts_pick_biggest_subreddit_and_a_competitor_seen_there(settings):
    sizes = {"productivity": 4_272_062, "getdisciplined": 1_900_000}

    def handler(req):
        q = dict(req.url.params)
        if req.url.path.endswith("subreddits/search"):
            return httpx.Response(200, json={"data": [{"display_name": q["subreddit"],
                                                       "subscribers": sizes[q["subreddit"]]}]})
        assert q["subreddit"] == "productivity"
        if q["query"] == "Streaks":
            return httpx.Response(200, json={"data": [{"id": "a", "title": "Streakseeker"}]})  # not a whole word
        return httpx.Response(200, json={"data": [{"id": "b", "title": "Loop vs Habitify?", "selftext": ""}]})

    facts = o.gather_facts(lead(), arctic(handler, settings), settings, date(2026, 12, 13))
    assert facts == {"subreddit": "productivity", "members": 4_272_062, "competitor": "Loop", "competitor_posts": 1}
    msg = o.outreach_message("Habitify", "Ferdinand", facts)
    assert msg == ("Hey Ferdinand, I've seen your competitor Loop getting talked about on Reddit and I think Habitify "
                   "should be there too. r/productivity has about 4.3M members, which is exactly the audience we can "
                   "target for you. Lmk if you think it's worth a shot.")


def test_message_never_claims_an_unverified_competitor():
    facts = {"subreddit": "SaaS", "members": 851_575, "competitor": "", "competitor_posts": 0}
    msg = o.outreach_message("Acme", "", facts, absent_from_reddit=True)
    assert msg.startswith("Hey there, I noticed Acme isn't showing up on Reddit yet")
    assert "competitor" not in msg and "r/SaaS has about 852K members" in msg
    assert "competitor" not in o.outreach_message("Acme", "Jo", {})


def test_first_name_skips_placeholders():
    assert o.first_name("Not publicly available") == ""
    assert o.first_name("Jane Doe, John Roe") == "Jane"


def test_email_gets_hidden_details_and_message(settings, tmp_path):
    from conftest import build_world, make_companies
    from test_pipeline import D1
    from reddketing.pipeline import run_pipeline

    svc, _, sender = build_world(settings, tmp_path, make_companies(2))
    run_pipeline(svc, run_date=D1)
    row = svc.sheets.read_records(schema.DAILY)[0]
    assert "Total Opportunity Score" not in row and row["Outreach Message"].startswith("Hey ")
    details = svc.sheets.read_records(schema.LEAD_DETAILS)
    assert {d["Record ID"] for d in details} >= {row["Record ID"]}
    html = sender.sent[0]["html"]
    assert "/100" in html and "Outreach message" in html  # score still in the email, from the hidden tab


def test_migration_backs_up_drops_columns_and_fills_messages(settings):
    import json
    from reddketing.database.google_sheets import MemorySheets
    from reddketing.database.migrate import migrate

    old_daily = ["Record ID", "Discovery Date", "Company Name", "Estimated MRR Minimum", "Founder Names",
                 "Relevant Subreddits", "Total Opportunity Score", "Lead Status", "Top Competitors", "Reddit Presence"]
    s = MemorySheets()
    s.tabs[schema.DAILY] = [old_daily, ["2026-12-01:a.io", "2026-12-01", "Acme", "60000", "Jane Doe",
                                        "r/SaaS; r/startups (audience fit, not source-verified)", "71", "Not a fit",
                                        "Rival", "No Reddit mentions in the last 12 months (searched x)."]]
    s.tabs[schema.FUNDED] = [["Record ID", "Company Name", "Founders", "Total Opportunity Score"],
                             ["2026-12-02:b.io", "Beta", "Sam Lee", "55"]]

    class Arctic:
        def set_deadline(self, d): pass
        def _get(self, path, params): return [{"display_name": params["subreddit"], "subscribers": 851_575}]
        def keyword_posts(self, sub, term, after): return [{"title": f"{term} is great"}]

    res = migrate(s, Arctic(), settings, date(2026, 12, 13))
    assert res == {"backed_up": 2, "messages": 2}
    daily = s.read_records(schema.DAILY)[0]
    assert "Lead Status" not in daily and "Total Opportunity Score" not in daily
    assert daily["Outreach Message"].startswith("Hey Jane, I've seen your competitor Rival")
    assert "r/SaaS has about 852K members" in daily["Outreach Message"]
    funded = s.read_records(schema.FUNDED)[0]
    assert funded["Outreach Message"].startswith("Hey Sam,") and "Founders" not in funded
    kept = {d["Record ID"]: json.loads(d["Details (JSON)"]) for d in s.read_records(schema.LEAD_DETAILS)}
    assert kept["2026-12-01:a.io"]["Lead Status"] == "Not a fit"
    assert migrate(s, Arctic(), settings, date(2026, 12, 13)) == {"backed_up": 0, "messages": 0}  # idempotent


def test_names_are_cleaned_for_the_message():
    assert o.first_name("Dr. jane Smith") == "Jane"
    assert o.first_name("Dr.") == ""
    msg = o.outreach_message("MDDHosting LLC", "", {"subreddit": "webhosting", "members": 50_000})
    assert "I think MDDHosting should" in msg and "LLC" not in msg
    assert o.display_company("Flourish Science Inc (Flourish)") == "Flourish Science"
    assert o.display_company("Science Corporation") == "Science Corporation"
