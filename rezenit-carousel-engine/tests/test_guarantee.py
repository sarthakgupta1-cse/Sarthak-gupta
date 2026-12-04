"""The '25 carousels every day' guarantee and reserve-library health."""
import os

import pytest

from conftest import FakeLLM
from rezenit.automation import generate_batch
from rezenit.automation.context import open_context
from rezenit.content.engine import load_reserve
from rezenit.content import quality
from rezenit.rendering.look import apply_look, choose_look

render = pytest.mark.skipif(os.environ.get("REZENIT_SKIP_RENDER") == "1", reason="rendering disabled")


class DeadLLM(FakeLLM):
    """The LLM provider is completely down all day."""
    def complete_json(self, *a, **k):
        from rezenit.llm import LLMError
        self.calls += 1
        raise LLMError("simulated outage")


class RuleBreakingLLM(FakeLLM):
    """The LLM is up, but every draft breaks the rules (uncited statistic)."""
    def complete_json(self, system, user, **k):
        out = super().complete_json(system, user, **k)
        for c in out.get("carousels", []):
            c["slides"][1]["body"] = "Studies show 73% of people relapse."
        return out


def test_reserve_library_is_large_and_clean(isolated_env):
    lib = load_reserve()
    assert len(lib) >= 38
    for c in ("sarthak", "shalini2"):
        assert sum(1 for r in lib if c in (r.get("creators") or [])) >= 10
    assert len({r["topic"] for r in lib}) == len(lib)
    for r in lib:
        p = {"creator": "tanmay", "sequence_number": 1, "slide_count": len(r["slides"]), "category": r["category"],
             "design_style": "minimal", "hook_style": "curiosity", "secondary_cta_type": "save",
             "secondary_cta_hint": "Save this.", "preferred_feature": "blocker", "topic_family": "open", "trend_seeds": []}
        p["creator"] = (r.get("creators") or ["tanmay"])[0]
        car = quality.normalize({k: v for k, v in r.items() if k not in ("key", "category", "creators")}, p, isolated_env,
                                "B", "2026-12-01")
        assert not quality.blocking(quality.check(car, p, isolated_env)), r["key"]


@render
def test_every_reserve_renders_in_every_identity(isolated_env, tmp_path):
    from rezenit.rendering.renderer import Renderer
    from rezenit.rendering.validation import blocking_render_issues
    styles = isolated_env.creative["design_styles"]
    with Renderer() as r:
        for i, res in enumerate(load_reserve()):
            p = {"creator": "x", "sequence_number": 1, "slide_count": len(res["slides"]), "category": res["category"],
                 "design_style": styles[i % len(styles)], "hook_style": "curiosity", "secondary_cta_type": "save",
                 "secondary_cta_hint": "Save.", "preferred_feature": "blocker", "topic_family": "open", "trend_seeds": []}
            for creator in res.get("creators") or isolated_env.creator_ids:
                car = quality.normalize({k: v for k, v in res.items() if k not in ("key", "category", "creators")},
                                        dict(p, creator=creator), isolated_env, "B", "2026-12-01")
                own = isolated_env.creators[creator].get("design_styles") or styles
                car["design_style"] = own[(i + isolated_env.creator_ids.index(creator)) % len(own)]
                look = choose_look(isolated_env.designs[creator], None, creator, f"{res['key']}-{creator}", "2026-12-01", [])
                design = apply_look(isolated_env.designs[creator], look)
                out = r.render_carousel(car, design, tmp_path / f"{res['key']}-{creator}")
                assert not blocking_render_issues(out), (res["key"], creator, car["design_style"], look, blocking_render_issues(out))


@render
@pytest.mark.parametrize("llm_cls", [DeadLLM, RuleBreakingLLM])
def test_full_day_even_when_llm_fails(isolated_env, llm_cls):
    ctx = open_context(fake=True)
    out = generate_batch.run(ctx, "2026-12-01", llm=llm_cls())
    assert out["status"] == "completed" and out["uploaded"] == 25, out
    kinds = {r["source_kind"] for r in ctx.engine.q("SELECT source_kind FROM carousels")}
    assert kinds == {"reserve"}


@render
def test_full_day_even_when_reserve_was_used_recently(isolated_env):
    """Second consecutive outage day: unused reserves run out, least-recently-used repeats fill the gap."""
    ctx = open_context(fake=True)
    assert generate_batch.run(ctx, "2026-12-01", llm=DeadLLM())["uploaded"] == 25
    day2 = generate_batch.run(ctx, "2026-12-02", llm=DeadLLM())
    assert day2["status"] == "completed" and day2["uploaded"] == 25
    rows = ctx.engine.q("SELECT qc_report FROM carousels WHERE batch_date='2026-12-02'")
    assert any(i["code"] == "reserve_repeat" for r in rows for i in r["qc_report"]["issues"])
