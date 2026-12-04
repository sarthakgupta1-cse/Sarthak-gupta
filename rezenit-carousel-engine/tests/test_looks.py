"""Per-carousel visual variety and the validator's handling of looks."""
import os
from collections import Counter

import pytest

from rezenit.content.memory import ContentMemory
from rezenit.rendering.look import (FINGERPRINT_DIMS, apply_look, choose_look, contrast, fingerprint, resolve_palette)
from rezenit.store.db import Store

render = pytest.mark.skipif(os.environ.get("REZENIT_SKIP_RENDER") == "1", reason="rendering disabled")


def test_every_palette_is_contrast_safe(isolated_env):
    for creator, design in isolated_env.designs.items():
        assert len(design["palettes"]) >= 6 and len(design["font_pairings"]) >= 6
        for pal in design["palettes"]:
            p = resolve_palette(pal)
            assert contrast(p["text"], p["bg"]) >= 7, (creator, pal["name"])
            assert contrast(p["muted"], p["bg"]) >= 4.5, (creator, pal["name"])
            assert contrast(p["card_text"], p["surface"]) >= 4.5, (creator, pal["name"])
            assert contrast(p["card_accent"], p["surface"]) >= 4.5, (creator, pal["name"])
            assert contrast(p["on_accent"], p["accent"]) >= 3, (creator, pal["name"])


def test_no_repeats_within_a_day_and_across_days(isolated_env, tmp_path):
    store = Store(tmp_path / "e.sqlite")
    memory = ContentMemory(store)
    seen_prints: dict[str, set] = {c: set() for c in isolated_env.creator_ids}
    for day in range(1, 11):
        date = f"2026-12-{day:02d}"
        for creator in isolated_env.creator_ids:
            taken = []
            for seq in range(1, 6):
                look = choose_look(isolated_env.designs[creator], memory, creator, f"{date}-{creator}-{seq:02d}", date, taken)
                taken.append(look)
                memory.remember({"id": f"{date}-{creator}-{seq:02d}", "batch_date": date, "creator": creator,
                                 "content": {"look": look, "slides": []}})
            assert len({t["palette"] for t in taken}) == 5          # 5 different palettes per creator per day
            assert len({t["fonts"] for t in taken}) == 5            # 5 different font pairings per creator per day
            prints = {fingerprint(t) for t in taken}
            assert not (prints & seen_prints[creator])               # no full combination ever repeats
            seen_prints[creator] |= prints
    # Over 10 days every palette and frame gets used (least-recently-used rotation).
    used = Counter(r["value"] for r in memory.recent("look_palette", 30, before="2026-12-31"))
    assert len(used) == 30


def test_apply_look_sets_fonts_and_case(isolated_env):
    d = isolated_env.designs["tanmay"]
    look = {"palette": "Acid", "fonts": "Oswald+Manrope", "frame": "full", "align": "center", "vpos": "top",
            "highlight": "marker", "hook": "solid", "counter": "word", "kicker": "plain", "deco": [], "scale": 1.0, "skin": 1, "hair": "C"}
    out = apply_look(d, look)
    assert out["typography"]["display"] == "Oswald" and out["typography"]["display_case"] == "uppercase"
    assert out["palette"]["accent"] == "#C6FF3D" and set(FINGERPRINT_DIMS) <= set(look)


@render
def test_validator_catches_nearly_invisible_text(isolated_env):
    from playwright.sync_api import sync_playwright
    from rezenit.config import chromium_executable
    from rezenit.rendering.renderer import FIT_AND_VALIDATE_JS, page_html
    body = ('<div class="slide"><div class="frame"><div class="topbar"><span class="counter">01/05</span></div>'
            '<div class="content" data-fit-box="1"><h1 class="headline" data-fs="80" data-min="44" data-check="text" '
            'style="color: rgba(255,255,255,0.05)">Hidden headline</h1></div></div></div>')
    with sync_playwright() as p:
        exe = chromium_executable()
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.set_content(page_html(body, isolated_env.designs["tanmay"]))
        res = pg.evaluate(FIT_AND_VALIDATE_JS, {"promoRegex": "zzz", "isPromo": False, "expectedCounter": "01/05",
                                                "families": []})
        b.close()
    assert any(i["code"] == "low_contrast" for i in res["issues"])
