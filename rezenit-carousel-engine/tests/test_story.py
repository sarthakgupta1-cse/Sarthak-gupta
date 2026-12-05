"""Story carousels (config/story.yaml): paintings or plain colour, centred text, nothing else."""
import os

import pytest

from rezenit.rendering import story
from rezenit.rendering.look import contrast

render = pytest.mark.skipif(os.environ.get("REZENIT_SKIP_RENDER") == "1", reason="rendering disabled")


def _car(cid="2026-12-06-tanmay-01", n=6):
    slides = [{"index": i, "total": n, "role": "hook" if i == 1 else "value",
               "headline": "Nobody tells you why the urge wins at night" if i == 1 else f"{i - 1}. A short title",
               "body": "" if i == 1 else "One or two concrete sentences that explain the point, with an example.\n\nAnd a next step.",
               "bullets": [], "visual": {"type": "none"}, "citations": [], "mood": "night" if i < 3 else "dawn"}
              for i in range(1, n + 1)]
    slides[-1]["cta_note"] = "Save this for tonight."
    return {"id": cid, "design_style": "minimal", "content": {"slides": slides}}


def test_every_painting_is_bundled_and_palettes_are_readable(isolated_env):
    s = isolated_env
    missing = [a["file"] for a in s.story["art"] if not story.art_file(a["file"]).exists()]
    assert not missing, missing
    moods = set(s.story["moods"])
    for a in s.story["art"]:
        assert moods & set(a["moods"]), a          # every painting is reachable from at least one writer mood
    for name, p in s.story["palettes"].items():
        assert contrast(p["text"], p["bg"]) >= 7, name
    for c, cfg in s.story["creators"].items():
        assert set(cfg["palettes"]) <= set(s.story["palettes"]), c


def test_each_creator_gets_its_art_plain_mix_and_no_repeats(isolated_env):
    s = isolated_env
    for creator, cfg in s.story["creators"].items():
        looks = []
        for seq in range(1, 6):
            looks.append(story.choose_story_look(s, None, creator, _car(f"2026-12-06-{creator}-{seq:02d}"), "2026-12-06", looks))
        arts = [lk for lk in looks if lk["mode"] == "art"]
        assert len(arts) == round(cfg["art"] * 5), creator
        plains = [lk["palette"] for lk in looks if lk["mode"] == "plain"]
        assert len(plains) == len(set(plains)), creator          # no plain colour twice in a creator's day
        used = [f for lk in arts for f in lk["art"]]
        assert len(used) == len(set(used)), creator              # no painting twice in a creator's day
        for lk in arts:
            assert len(lk["art"]) == 6


@render
@pytest.mark.parametrize("mode", ["art", "plain"])
def test_story_slides_render_cleanly(isolated_env, tmp_path, mode):
    from rezenit.rendering.renderer import Renderer
    from rezenit.rendering.validation import blocking_render_issues
    s = isolated_env
    car = _car()
    look = story.choose_story_look(s, None, "tanmay", car, "2026-12-06", [], attempt=0 if mode == "art" else 1)
    assert look["mode"] == mode
    design = story.story_design(s, s.designs["tanmay"], look)
    with Renderer() as r:
        out = r.render_carousel(car, design, tmp_path / mode)
    assert not blocking_render_issues(out), blocking_render_issues(out)
    html = (tmp_path / mode / "_html" / "slide-02.html").read_text()
    assert "counter" not in html and "footer" not in html and "Source" not in html   # nothing but the text
