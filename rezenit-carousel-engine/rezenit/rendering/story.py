"""Story carousels: the TikTok/Instagram photo-carousel look (config/story.yaml).

One full-bleed background per slide — a public-domain painting chosen by the slide's mood, or one plain colour
for the whole carousel — and centred text in TikTok Sans. Nothing else on the slide: no name, no counter, no
footer, no decoration. The words carry the carousel.
"""
from __future__ import annotations

import hashlib
import html
import random
import re
from pathlib import Path

from ..config import FONTS_DIR
from ..util.log import get_logger

log = get_logger("story")
esc = html.escape
DEFAULT_MOOD = {"hook": "night", "last": "dawn"}


def _rng(*parts) -> random.Random:
    return random.Random(int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def enabled(settings) -> bool:
    return bool((getattr(settings, "story", None) or {}).get("enabled"))


# ----------------------------------------------------------------------------- look
def choose_story_look(settings, memory, creator: str, car: dict, batch_date: str, today_looks: list[dict],
                      attempt: int = 0) -> dict:
    """Background mode + palette (plain) or one painting per slide (art), varied across the day and recent days."""
    cfg = settings.story
    ccfg = cfg.get("creators", {}).get(creator, {})
    share = float(ccfg.get("art", 0.5))
    today = [lk for lk in today_looks if lk and lk.get("mode")]
    n_art = sum(1 for lk in today if lk["mode"] == "art")
    mode = "art" if n_art < round(share * (len(today) + 1)) else "plain"
    if attempt:                                   # a render retry switches background type
        mode = "plain" if mode == "art" else "art"
    if mode == "art" and len(available_art(settings)) < len(car["content"]["slides"]):
        mode = "plain"
    rng = _rng(car["id"], attempt)
    look = {"format": "story", "mode": mode, "fonts": cfg.get("font", "TikTok Sans"), "frame": f"story-{mode}"}
    if mode == "plain":
        names = ccfg.get("palettes") or list(cfg["palettes"])
        used_today = {lk.get("palette") for lk in today}
        recent = memory.values("look_palette", 6, before=batch_date, creator=creator) if memory else []
        def score(n):
            age = recent.index(n) if n in recent else 99
            return (n in used_today, -age, rng.random())
        look["palette"] = sorted(names, key=score)[0]
        return look
    look["palette"] = "Art"
    look["art"] = pick_paintings(settings, memory, car, batch_date, today, rng)
    return look


def pick_paintings(settings, memory, car: dict, batch_date: str, today_looks: list[dict], rng) -> list[str]:
    library = available_art(settings)
    if len(library) < len(car["content"]["slides"]):
        raise FileNotFoundError("not enough bundled paintings")
    recent = set(memory.values("art", 10, before=batch_date)) if memory else set()
    today = {f for lk in today_looks for f in (lk.get("art") or [])}
    slides = car["content"]["slides"]
    chosen: list[str] = []
    for i, s in enumerate(slides):
        role = "hook" if i == 0 else "last" if i == len(slides) - 1 else "value"
        mood = str(s.get("mood") or DEFAULT_MOOD.get(role, "")).lower().strip()
        def score(a):
            return ((mood in a["moods"]) * 3 + (a["file"] not in recent) * 2 + (a["file"] not in today) * 2
                    + rng.random())
        options = [a for a in library if a["file"] not in chosen]
        fresh = [a for a in options if a["file"] not in today]
        if len(fresh) >= len(slides) - i:        # never repeat a painting within the day while the library allows
            options = fresh
        chosen.append(max(options, key=score)["file"])
    return chosen


# ----------------------------------------------------------------------------- paintings
ART_DIR = Path(__file__).resolve().parents[2] / "design" / "art"


def art_file(file: str) -> Path:
    """Bundled copy of a painting: design/art/<sha1(file)[:12]>.jpg, pre-cropped to 1080x1350.
    (Downloaded once from The Met Open Access by tools/bundle_art.py; carousels never depend on the network to render.)"""
    return ART_DIR / (hashlib.sha1(file.encode()).hexdigest()[:12] + ".jpg")


def available_art(settings) -> list[dict]:
    return [a for a in settings.story.get("art", []) if art_file(a["file"]).exists()]


def painting_path(settings, file: str) -> Path:
    path = art_file(file)
    if not path.exists():
        raise FileNotFoundError(f"painting not bundled: {file}")
    return path


def dim_for(path: Path) -> float:
    """How much to darken a painting so white text in the centre stays readable (busy/bright → darker)."""
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        g = im.convert("L")
        w, h = g.size
        r = 1080 / 1350
        if w / h > r:
            nw = int(h * r)
            g = g.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w / r)
            g = g.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        w, h = g.size
        band = g.crop((int(w * .08), int(h * .25), int(w * .92), int(h * .75)))
        st = ImageStat.Stat(band)
    mean, sd = st.mean[0] / 255, st.stddev[0] / 255
    return round(max(0.25, min(0.66, 1 - 0.3 / max(mean, 0.01) + sd * 0.6)), 2)


def story_design(settings, base_design: dict, look: dict) -> dict:
    """Design dict for the renderer and the pixel checks."""
    d = {"creator": base_design.get("creator"), "format": "story", "look": look, "font": look.get("fonts")}
    if look.get("mode") == "art":
        d["palette"] = {"bg": "#000000", "text": "#FFFFFF"}
        d["skip_edge_check"] = True
        paths = [painting_path(settings, f) for f in look.get("art") or []]   # raises if a painting is not bundled
        d["art_files"] = [{"uri": pth.as_uri(), "dim": dim_for(pth)} for pth in paths]
    else:
        d["palette"] = dict(settings.story["palettes"][look["palette"]])
    d["allowed_backgrounds"] = [d["palette"]["bg"]]
    return d


# ----------------------------------------------------------------------------- html
def _rich(text: str) -> str:
    t = esc(text or "")
    t = re.sub(r"\[\[(.+?)\]\]", r"\1", t)                  # no highlight styling: plain words
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t.replace("\n", "<br>")


def slide_body(slide: dict, design: dict) -> str:
    hook = slide["role"] == "hook"
    last = slide["index"] == slide["total"]
    head = slide.get("headline", "")
    parts = []
    if hook:
        parts.append(f'<h1 class="st-hook" data-fs="74" data-min="44" data-check="text">{_rich(head)}</h1>')
        if slide.get("body"):
            parts.append(f'<p class="st-sub" data-fs="42" data-min="30" data-check="text">{_rich(slide["body"])}</p>')
    else:
        if head:
            parts.append(f'<h2 class="st-title" data-fs="54" data-min="36" data-check="text">{_rich(head)}</h2>')
        if slide.get("body"):
            parts.append(f'<p class="st-body" data-fs="44" data-min="30" data-check="text">{_rich(slide["body"])}</p>')
        lines = [b for b in slide.get("bullets") or [] if b.strip()]
        if not lines:                     # reserve carousels: flatten checklists, timelines, comparisons… into lines
            from .formats import visual_lines
            v = slide.get("visual") or {}
            if v.get("type") == "big_number":
                lines = [f'{v.get("value", "")} {v.get("label", "")}'.strip()]
            elif v.get("type") not in ("meme", "comic", "chat"):
                lines = visual_lines(v)
            else:
                lines = visual_lines(v)[:3]
        if lines:
            parts.append('<p class="st-body" data-fs="44" data-min="30" data-check="text">'
                         + "<br>".join(_rich(b) for b in lines) + "</p>")
    if last and slide.get("cta_note"):
        parts.append(f'<p class="st-body st-cta" data-fs="44" data-min="30" data-check="text">{_rich(slide["cta_note"])}</p>')
    return "".join(parts)


CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1350px; }
body { background: var(--bg); color: var(--text); font-family: "TikTok Sans", sans-serif;
  -webkit-font-smoothing: antialiased; }
.slide { position: relative; width: 1080px; height: 1350px; overflow: hidden; background-color: var(--bg);
  background-size: cover; background-position: center; }
.shade { position: absolute; inset: 0; }
.box { position: absolute; inset: 110px 90px; display: flex; flex-direction: column; align-items: center;
  justify-content: safe center; gap: 34px; text-align: center; overflow: hidden; }
.st-hook { font-weight: 700; line-height: 1.14; max-width: 880px; text-wrap: balance; }
.st-sub { font-weight: 500; line-height: 1.3; max-width: 820px; text-wrap: balance; }
.st-title { font-weight: 700; line-height: 1.18; max-width: 880px; text-wrap: balance; }
.st-body { font-weight: 500; line-height: 1.36; max-width: 880px; text-wrap: pretty; }
strong { font-weight: 700; }
.art .box { text-shadow: 0 0 1.5px rgba(0,0,0,.95), 0 1px 2px rgba(0,0,0,.9), 0 2px 10px rgba(0,0,0,.6); }
"""


def page_html(slide: dict, design: dict) -> str:
    look = design["look"]
    p = design["palette"]
    font = (FONTS_DIR / "TikTokSans-Variable.ttf").as_uri()
    bg_style, shade, cls = "", "", "plain"
    if look.get("mode") == "art":
        files = design["art_files"]
        art = files[(slide["index"] - 1) % len(files)]
        bg_style = f' style="background-image:url(\'{art["uri"]}\')"'
        shade = f'<div class="shade" style="background:rgba(0,0,0,{art["dim"]})"></div>'
        cls = "art"
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>'
            f'@font-face {{ font-family: "TikTok Sans"; src: url("{font}") format("truetype"); font-weight: 300 900; font-display: block; }}'
            f':root {{ --bg: {p["bg"]}; --text: {p["text"]}; }}{CSS}</style></head><body>'
            f'<div class="slide {cls}" data-index="{slide["index"]}" data-total="{slide["total"]}"{bg_style}>{shade}'
            f'<div class="box" data-fit-box="1">{slide_body(slide, design)}</div></div></body></html>')
