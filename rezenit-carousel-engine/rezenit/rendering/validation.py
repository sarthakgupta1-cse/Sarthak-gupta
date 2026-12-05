"""Pixel-level validation of rendered PNGs (complements the DOM checks in renderer.py)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageStat

W, H = 1080, 1350


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _dist(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def validate_png(path: Path, design: dict) -> list[dict]:
    issues = []
    with Image.open(path) as im:
        if im.size != (W, H):
            issues.append({"code": "wrong_dimensions", "detail": f"{im.size}"})
        if im.format != "PNG":
            issues.append({"code": "wrong_format", "detail": str(im.format)})
        rgb = im.convert("RGB")
        stat = ImageStat.Stat(rgb)
        if max(stat.stddev) < 6:
            issues.append({"code": "blank_image", "detail": f"stddev {stat.stddev}"})
        # Creator identity: the frame edge (4px border strips) must sit close to the creator's palette.
        allowed = [_hex(c) for c in design.get("allowed_backgrounds", [])] + [_hex(design["palette"]["bg"]), (0, 0, 0)]
        samples = [rgb.getpixel((x, y)) for x, y in ((6, 200), (W - 7, 600), (6, H - 300), (W - 7, 1000), (540, 30), (540, H - 30))]
        avg_dist = sum(min(_dist(s, a) for a in allowed) for s in samples) / len(samples)
        if avg_dist > 70 and not design.get("skip_edge_check"):   # painting backgrounds have no fixed palette
            issues.append({"code": "palette_mismatch", "detail": f"edge colours {samples[:2]} far from {design['creator']} palette ({avg_dist:.0f})"})
    return issues


def blocking_render_issues(results: list[dict]) -> list[str]:
    hard = {"content_overflow", "out_of_bounds", "clipped_by_box", "text_clipped_horizontally", "text_too_small",
            "overlap", "missing_image", "font_not_loaded", "bad_numbering", "promo_wording", "image_present",
            "wrong_dimensions", "wrong_format", "blank_image", "palette_mismatch", "low_contrast"}
    out = []
    for r in results:
        for i in r["issues"]:
            if i["code"] in hard:
                out.append(f"slide {r['index']}: {i['code']} ({i.get('detail', '')})")
    return out
