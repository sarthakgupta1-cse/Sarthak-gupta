from collections import Counter

from rezenit.content.planner import plan_batch
from rezenit.research import trend_scorer
from rezenit.research.models import ResearchItem
from rezenit.research.source_validator import sanitize_item
from rezenit.store.db import Store


def test_plan_is_diverse_and_reproducible(isolated_env):
    s = isolated_env
    eng = Store(s.data_dir / "engine.sqlite")
    plans = plan_batch(s, eng, None, "2026-12-01")
    assert len(plans) == 25
    assert Counter(p.creator for p in plans) == {c: 5 for c in s.creator_ids}
    for c in s.creator_ids:
        assert len({p.design_style for p in plans if p.creator == c}) == 5
        own = s.creators[c].get("design_styles")
        if own:   # text-first creators use exactly their own five layouts and never an excluded category
            assert {p.design_style for p in plans if p.creator == c} == set(own)
            assert not {p.category for p in plans if p.creator == c} & set(s.creators[c].get("exclude_categories", []))
    illustrated = [p for p in plans if not s.creators[p.creator].get("design_styles")]
    assert {p.design_style for p in illustrated} == set(s.creative["design_styles"])
    assert len({p.category for p in plans}) == 25
    assert max(Counter(p.hook_style for p in plans).values()) <= 3
    # Proven slide-1 hook formats: every slot has one, 5 different per creator, at most 2 of a format per day.
    assert all(p.hook_format in s.creative["hook_formats"] for p in plans)
    for c in s.creator_ids:
        assert len({p.hook_format for p in plans if p.creator == c}) == 5
    assert max(Counter(p.hook_format for p in plans).values()) <= 2
    assert max(Counter(p.preferred_feature for p in plans).values()) <= 3
    assert set(Counter(p.slide_count for p in plans)) <= {5, 6, 7}
    assert len({p.secondary_cta_hint for p in plans}) >= 8
    again = plan_batch(s, eng, None, "2026-12-01")
    assert [p.category for p in again] == [p.category for p in plans]


def test_scoring_never_invents_metrics():
    item = ResearchItem("tiktok", "brave_search_index", "https://www.tiktok.com/@x/video/1", "quit p*rn tips", age_hours=30)
    f = trend_scorer.factor_values(item, relevance=1.0)
    assert f["velocity"] is None and f["relative"] is None
    score, conf = trend_scorer.score(f)
    assert conf < 0.6
    rich = ResearchItem("reddit", "arctic_shift_api", "https://www.reddit.com/r/pornfree/comments/a/", "t",
                        metrics={"score": 300, "comments": 80}, age_hours=30, baseline={"median_score": 10, "median_comments": 5})
    s2, c2 = trend_scorer.score(trend_scorer.factor_values(rich, 1.0))
    assert c2 > conf and s2 > score


def test_sanitizer_strips_handles_and_rejects_wrong_hosts():
    ok = sanitize_item(ResearchItem("reddit", "m", "https://www.reddit.com/r/x/comments/1/", "ask u/someone or @handle"), [])
    assert "u/[user]" in ok.title and "@[user]" in ok.title
    assert sanitize_item(ResearchItem("reddit", "m", "https://evil.example.com/x", "t"), []) is None
    assert sanitize_item(ResearchItem("reddit", "m", "https://www.reddit.com/r/x/comments/1/", "nsfw stuff"), ["nsfw"]) is None


def test_hook_format_reaches_writer_and_qc(isolated_env):
    import re

    from rezenit.content.writer import slot_brief
    s = isolated_env
    for key, f in s.creative["hook_formats"].items():
        for ex in f["examples"]:                      # every example matches its own pattern
            assert re.search(f["pattern"], ex, re.I), (key, ex)
    plan = plan_batch(s, Store(s.data_dir / "engine.sqlite"), None, "2026-12-01")[0].to_dict()
    brief = slot_brief(s, plan)
    assert s.creative["hook_formats"][plan["hook_format"]]["template"] in brief["slide_1_hook_format"]
