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


def test_every_carousel_gets_images_in_each_creators_mix_and_no_repeats(isolated_env):
    s = isolated_env
    expect = {"tanmay": {"art": (2, 3), "photo": (2, 3)}, "yash": {"art": (2, 3), "photo": (2, 3)},
              "sarthak": {"art": (3, 4), "photo": (1, 2)}, "shalini": {"art": (5, 5)}, "shalini2": {"art": (5, 5)}}
    for creator, cfg in s.story["creators"].items():
        looks = []
        for seq in range(1, 6):
            looks.append(story.choose_story_look(s, None, creator, _car(f"2026-12-06-{creator}-{seq:02d}"), "2026-12-06", looks))
        assert all(lk["mode"] in ("art", "photo") for lk in looks), creator   # never a plain background
        for mode, (lo, hi) in expect[creator].items():
            assert lo <= sum(lk["mode"] == mode for lk in looks) <= hi, (creator, mode, [lk["mode"] for lk in looks])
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
    # tanmay's day (art 0.5, photo 0.5): the mode behind its share is picked; plain only as the last resort
    if mode == "plain":
        s.story["creators"]["tanmay"] = {"art": 0.5, "photo": 0.5, "palettes": ["Black"]}
        look = story.choose_story_look(s, None, "tanmay", car, "2026-12-06", [])
        look.update(mode="plain", frame="story-plain", art=[], palette="Black")
    else:
        prior = {"photo": [{"mode": "art"}], "art": [{"mode": "photo"}]}[mode]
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


def test_retry_switches_image_type_and_plain_only_when_libraries_are_short(isolated_env, monkeypatch):
    s = isolated_env
    first = story.choose_story_look(s, None, "tanmay", _car(), "2026-12-06", [])
    retry = story.choose_story_look(s, None, "tanmay", _car(), "2026-12-06", [], attempt=1)
    assert {first["mode"], retry["mode"]} == {"art", "photo"}
    assert story.choose_story_look(s, None, "shalini", _car(), "2026-12-06", [], attempt=1)["mode"] == "art"
    monkeypatch.setattr(story, "available_art", lambda settings, mode: [] if mode == "art" else
                        [{"file": f"commons:{i}.jpg", "moods": []} for i in range(10)])
    assert story.choose_story_look(s, None, "shalini", _car(), "2026-12-06", [])["mode"] == "photo"
    monkeypatch.setattr(story, "available_art", lambda settings, mode: [])
    assert story.choose_story_look(s, None, "shalini", _car(), "2026-12-06", [])["mode"] == "plain"


def test_cta_variants_alternate_and_copy_matches_the_feature(isolated_env):
    s = isolated_env
    looks = []
    for seq in range(1, 7):
        car = _car(f"2026-12-09-yash-{seq:02d}")
        car["feature"] = "cooldown"
        looks.append(story.choose_story_look(s, None, "yash", car, "2026-12-09", looks))
    variants = [lk["cta"]["variant"] for lk in looks]
    assert variants.count("A") == variants.count("B") == 3, variants
    assert all(lk["cta"]["headline"] == s.story["cta"]["headlines"]["cooldown"] for lk in looks)
    assert all(lk["cta"]["caption"] in s.story["cta"]["caption_lines"] for lk in looks)
    for line in s.story["cta"]["caption_lines"] + list(s.story["cta"]["headlines"].values()):
        assert "porn" not in line.lower() and "free" not in line.lower(), line     # censored; no price claims


def test_caption_gets_one_cta_line_before_sources_and_credits(isolated_env):
    s = isolated_env
    by = [p["file"] for p in s.story["photos"] if p["license"].startswith("CC BY")]
    look = {"mode": "photo", "art": by[:2], "cta": {"variant": "A", "caption": s.story["cta"]["caption_lines"][0]}}
    cap = story.caption_with_credits("Save this.\n\nSources: Smith 2020", s, look)
    cta = s.story["cta"]["caption_lines"][0]
    assert cap.index("Save this.") < cap.index(cta) < cap.index("Sources:") < cap.index("Photos:")
    assert story.caption_with_credits(cap, s, look) == cap                       # re-render: nothing stacks
    other = {**look, "cta": {"variant": "B", "caption": s.story["cta"]["caption_lines"][1]}}
    again = story.caption_with_credits(cap, s, other)
    assert cta not in again and again.count("link in bio") + again.count("Link in bio") == 1
    long = story.caption_with_credits("x " * 900 + "\n\nSources: " + "; ".join(f"Ref {i}" for i in range(80)), s, look)
    assert len(long) <= story.CAPTION_MAX and cta in long and "Photos:" in long


@render
@pytest.mark.parametrize("variant", ["A", "B"])
def test_cta_slide_renders_after_the_content(isolated_env, tmp_path, variant):
    from rezenit.rendering.renderer import Renderer
    from rezenit.rendering.validation import blocking_render_issues
    s = isolated_env
    car = _car(n=4)
    car["feature"] = "accountability"
    look = story.choose_story_look(s, None, "shalini", car, "2026-12-09", [])
    look["cta"]["variant"] = variant
    with Renderer() as r:
        out = r.render_carousel(car, story.story_design(s, s.designs["shalini"], look), tmp_path / variant)
    assert len(out) == 5 and out[-1]["cta"] == variant
    assert not blocking_render_issues(out), blocking_render_issues(out)
    html = (tmp_path / variant / "_html" / "slide-05.html").read_text()
    assert "Google Play" in html and "Link in bio" in html and ("folder.jpg" in html) == (variant == "A")
    assert "Google Play" not in (tmp_path / variant / "_html" / "slide-04.html").read_text()
