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
    images = s.story["art"] + s.story["photos"]
    missing = [a["file"] for a in images if not story.art_file(a["file"]).exists()]
    assert not missing, missing
    moods = set(s.story["moods"])
    for a in images:
        assert moods & set(a["moods"]), a          # every image is reachable from at least one writer mood
    for p in s.story["photos"]:                    # attribution-only licences: no share-alike, NC or ND
        assert p["license"] in ("CC0", "Public domain") or p["license"].startswith("CC BY "), p
        assert "SA" not in p["license"] and "NC" not in p["license"] and "ND" not in p["license"], p
        assert p.get("credit"), p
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
        for mode in ("art", "photo"):
            assert sum(lk["mode"] == mode for lk in looks) == round(cfg.get(mode, 0) * 5), (creator, mode)
        plains = [lk["palette"] for lk in looks if lk["mode"] == "plain"]
        assert len(plains) == len(set(plains)), creator          # no plain colour twice in a creator's day
        images = [lk for lk in looks if lk["mode"] in ("art", "photo")]
        used = [f for lk in images for f in lk["art"]]
        assert len(used) == len(set(used)), creator              # no painting or photo twice in a creator's day
        for lk in images:
            assert len(lk["art"]) == 6
            prefix = "met:" if lk["mode"] == "art" else "commons:"
            assert all(f.startswith(prefix) for f in lk["art"]), lk


def test_cc_by_photos_are_credited_in_the_caption_once(isolated_env):
    s = isolated_env
    by = [p["file"] for p in s.story["photos"] if p["license"].startswith("CC BY")]
    free = [p["file"] for p in s.story["photos"] if not p["license"].startswith("CC BY")]
    look = {"mode": "photo", "art": by[:2] + free[:2]}
    cap = story.caption_with_credits("Save this.", s, look)
    assert cap.startswith("Save this.\n\nPhotos: ") and cap.count("Wikimedia Commons") == 2
    assert story.caption_with_credits(cap, s, look) == cap                       # re-render: no stacking
    assert story.caption_with_credits(cap, s, {"mode": "plain"}) == "Save this."  # fell back to plain: no credits
    assert story.caption_with_credits("Hi", s, {"mode": "photo", "art": free[:3]}) == "Hi"


@render
@pytest.mark.parametrize("mode", ["art", "photo", "plain"])
def test_story_slides_render_cleanly(isolated_env, tmp_path, mode):
    from rezenit.rendering.renderer import Renderer
    from rezenit.rendering.validation import blocking_render_issues
    s = isolated_env
    car = _car()
    # tanmay's day (art 0.4, photo 0.4) goes plain, photo, art, photo, art
    prior = {"plain": [], "photo": [{"mode": "plain"}], "art": [{"mode": "plain"}, {"mode": "photo", "art": []}]}[mode]
    look = story.choose_story_look(s, None, "tanmay", car, "2026-12-06", prior)
    assert look["mode"] == mode
    design = story.story_design(s, s.designs["tanmay"], look)
    with Renderer() as r:
        out = r.render_carousel(car, design, tmp_path / mode)
    assert not blocking_render_issues(out), blocking_render_issues(out)
    html = (tmp_path / mode / "_html" / "slide-02.html").read_text()
    assert "counter" not in html and "footer" not in html and "Source" not in html   # nothing but the text


def test_hook_slide_keeps_bullets_and_visual_copy(isolated_env):
    hook = {"index": 1, "total": 6, "role": "hook", "headline": "3 signs", "body": "", "bullets": ["one", "two"],
            "visual": {"type": "none"}}
    html = story.slide_body(hook, {})
    assert "one" in html and "two" in html
    hook2 = {**hook, "bullets": [], "visual": {"type": "big_number", "value": "90", "label": "days"}}
    assert "90 days" in story.slide_body(hook2, {})


def test_caption_sources_skip_practice_tips(isolated_env):
    from rezenit.content.quality import _caption_with_sources
    s = isolated_env
    cap = _caption_with_sources("Hi", [{"short": "Smith 2020", "level": "study"}, {"short": "Tip", "level": "practice"}], s)
    assert cap == "Hi\n\nSources: Smith 2020"
    assert _caption_with_sources("Hi", [{"short": "Tip", "level": "practice"}], s) == "Hi"


def test_photo_credits_never_push_the_caption_over_the_limit(isolated_env):
    s = isolated_env
    by = [p["file"] for p in s.story["photos"] if p["license"].startswith("CC BY")]
    look = {"mode": "photo", "art": by[:6]}
    long_caption = ("This is a sentence about urges at night. " * 60).strip()
    cap = story.caption_with_credits(long_caption, s, look)
    assert len(cap) <= story.CAPTION_MAX and "\n\nPhotos: " in cap
    assert cap.split("\n\nPhotos: ")[0].endswith(".")                     # cut at a sentence boundary
    assert story.caption_with_credits(cap, s, look) == cap                  # stable on re-render


def test_caption_trim_keeps_the_sources_block(isolated_env):
    s = isolated_env
    by = [p["file"] for p in s.story["photos"] if p["license"].startswith("CC BY")]
    look = {"mode": "photo", "art": by[:6]}
    caption = ("A sentence about urges at night. " * 50).strip() + "\n\nSources: Smith 2020; Lee 2019"
    cap = story.caption_with_credits(caption, s, look)
    assert len(cap) <= story.CAPTION_MAX
    assert "\n\nSources: Smith 2020; Lee 2019\n\nPhotos: " in cap


@pytest.mark.parametrize("n_sources", [0, 5, 60, 400])
def test_caption_with_credits_never_exceeds_the_limit(isolated_env, n_sources):
    s = isolated_env
    by = [p["file"] for p in s.story["photos"] if p["license"].startswith("CC BY")]
    look = {"mode": "photo", "art": by[:6]}
    sources = ("\n\nSources: " + "; ".join(f"Author{i} 20{i % 100:02d}" for i in range(n_sources))) if n_sources else ""
    for text in ("Short caption.", ("A sentence about urges. " * 80).strip()):
        cap = story.caption_with_credits(text + sources, s, look)
        assert len(cap) <= story.CAPTION_MAX, (n_sources, len(cap))
        assert "Photos: " in cap
        assert story.caption_with_credits(cap, s, look) == cap                  # stable on re-render
