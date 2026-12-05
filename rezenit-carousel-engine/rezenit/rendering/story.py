"""Story carousels: the TikTok/Instagram photo-carousel look (config/story.yaml).

One full-bleed background per slide — a public-domain painting or a gym photo chosen by the slide's mood, or one
plain colour for the whole carousel — and centred text in TikTok Sans. Nothing else on the slide: no name, no counter, no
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
    """Background mode — plain colour, one painting per slide (art) or one gym photo per slide (photo) — following
    each creator's shares in config/story.yaml, varied across the day and recent days."""
    cfg = settings.story
    ccfg = cfg.get("creators", {}).get(creator, {})
    today = [lk for lk in today_looks if lk and lk.get("mode")]
    mode = "plain"
    for m in IMAGE_MODES:                         # the first image mode that is behind its share gets this carousel
        share = float(ccfg.get(m, 0.5 if m == "art" else 0))
        if sum(1 for lk in today if lk["mode"] == m) < round(share * (len(today) + 1)):
            mode = m
            break
    if attempt:                                   # a render retry switches background type
        mode = "plain" if mode != "plain" else "art"
    if mode != "plain" and len(available_art(settings, mode)) < len(car["content"]["slides"]):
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
    look["palette"] = "Art" if mode == "art" else "Photo"
    look["art"] = pick_paintings(settings, memory, car, batch_date, today, rng, mode)
    return look


def pick_paintings(settings, memory, car: dict, batch_date: str, today_looks: list[dict], rng,
                   mode: str = "art") -> list[str]:
    """One background per slide from the mode's library (paintings or photos), matched on the slide's mood."""
    library = available_art(settings, mode)
    if len(library) < len(car["content"]["slides"]):
        raise FileNotFoundError(f"not enough bundled {LIBRARY[mode]}")
    recent = set(memory.values("art", 10, before=batch_date)) if memory else set()
    today = {f for lk in today_looks for f in (lk.get("art") or [])}
    slides = car["content"]["slides"]
    chosen: list[str] = []
    for i, s in enumerate(slides):
        role = "hook" if i == 0 else "last" if i == len(slides) - 1 else "value"
        mood = str(s.get("mood") or (DEFAULT_MOOD.get(role, "") if mode == "art" else "gym")).lower().strip()
        def score(a):
            return ((mood in a["moods"]) * 3 + (a["file"] not in recent) * 2 + (a["file"] not in today) * 2
                    + rng.random())
        options = [a for a in library if a["file"] not in chosen]
        fresh = [a for a in options if a["file"] not in today]
        if len(fresh) >= len(slides) - i:        # never repeat a painting within the day while the library allows
            options = fresh
        chosen.append(max(options, key=score)["file"])
    return chosen


# ----------------------------------------------------------------------------- paintings and photos
ART_DIR = Path(__file__).resolve().parents[2] / "design" / "art"
PHOTO_DIR = Path(__file__).resolve().parents[2] / "design" / "photos"
IMAGE_MODES = ("photo", "art")
LIBRARY = {"art": "art", "photo": "photos"}          # mode -> config/story.yaml list
FREE_LICENSES = ("CC0", "Public domain")             # anything else (CC BY …) is credited in the caption


def art_file(file: str) -> Path:
    """Bundled copy of a background: design/art/ (met:… paintings) or design/photos/ (commons:… photos), named
    <sha1(id)[:12]>.jpg and pre-cropped to 1080x1350 by tools/bundle_art.py, so rendering never needs the network."""
    folder = PHOTO_DIR if file.startswith("commons:") else ART_DIR
    return folder / (hashlib.sha1(file.encode()).hexdigest()[:12] + ".jpg")


def available_art(settings, mode: str = "art") -> list[dict]:
    return [a for a in settings.story.get(LIBRARY[mode], []) if art_file(a["file"]).exists()]


def photo_credits(settings, look: dict) -> list[str]:
    """'Name (CC BY 2.0)' for every photo in the look whose licence asks for attribution."""
    if (look or {}).get("mode") != "photo":
        return []
    by = {p["file"]: p for p in settings.story.get("photos", [])}
    out = []
    for f in look.get("art") or []:
        p = by.get(f)
        if p and not any(x in p.get("license", "") for x in FREE_LICENSES):
            c = f'{p.get("credit") or "Unknown"} ({p["license"]}, Wikimedia Commons)'
            if c not in out:
                out.append(c)
    return out


CAPTION_MAX = 1500                                   # same limit as the blocking QC check (quality.py)


def _trim(text: str, n: int, sep: str = " ") -> str:
    """Shorten text to at most n characters, at a sentence end or a `sep` boundary, marking a cut with '…'."""
    if len(text) <= n:
        return text
    if n <= 1:
        return ""
    cut = text[:n - 1]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("\n"))
    if sep == " " and end > n // 2:
        return cut[:end + 1].rstrip()
    head = cut.rsplit(sep, 1)[0].rstrip() if sep in cut else cut
    return head + "…"


def caption_with_credits(caption: str, settings, look: dict, max_len: int = CAPTION_MAX) -> str:
    """Caption plus a 'Photos:' credit line (replacing any earlier one, so re-renders never stack credits).
    The credits are required by the licence, so if the total would pass the caption limit the caption text is
    shortened first; the trailing 'Sources:' block is cut (between entries) only if it alone still does not fit.
    The result is never longer than max_len."""
    base = re.sub(r"\n*Photos: [^\n]*$", "", caption.rstrip())
    credits = photo_credits(settings, look)
    if not credits:
        return base
    m = re.search(r"\n\nSources: [^\n]*$", base)
    text, sources = (base[:m.start()], m.group(0)) if m else (base, "")
    line = "\n\nPhotos: " + "; ".join(credits)
    if len(line) > max_len:                               # cannot happen with real credits; never exceed the limit
        return _trim(line.strip(), max_len, "; ")
    if len(sources) > max_len - len(line):                # sources alone do not fit: keep as many entries as fit
        sources = _trim(sources, max_len - len(line), "; ")
    text = _trim(text, max_len - len(line) - len(sources))
    out = (text + sources + line).lstrip()
    return out if len(out) <= max_len else _trim(out, max_len)


def painting_path(settings, file: str) -> Path:
    path = art_file(file)
    if not path.exists():
        raise FileNotFoundError(f"painting not bundled: {file}")
    return path


def dim_for(path: Path, floor: float = 0.25) -> float:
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
    return round(max(floor, min(0.7, 1 - 0.3 / max(mean, 0.01) + sd * 0.6)), 2)


def story_design(settings, base_design: dict, look: dict) -> dict:
    """Design dict for the renderer and the pixel checks."""
    d = {"creator": base_design.get("creator"), "format": "story", "look": look, "font": look.get("fonts")}
    if look.get("mode") in IMAGE_MODES:
        d["palette"] = {"bg": "#000000", "text": "#FFFFFF"}
        d["skip_edge_check"] = True
        paths = [painting_path(settings, f) for f in look.get("art") or []]   # raises if an image is not bundled
        floor = 0.45 if look["mode"] == "photo" else 0.25                     # photos are busier than paintings
        d["art_files"] = [{"uri": pth.as_uri(), "dim": dim_for(pth, floor)} for pth in paths]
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


def _extra_lines(slide: dict) -> list[str]:
    """Bullets, or a reserve carousel's checklist / timeline / comparison / chat flattened into plain lines."""
    lines = [b for b in slide.get("bullets") or [] if b.strip()]
    if lines:
        return lines
    from .formats import visual_lines
    v = slide.get("visual") or {}
    if not v or v.get("type") in (None, "none"):
        return []
    if v.get("type") == "big_number":
        return [f'{v.get("value", "")} {v.get("label", "")}'.strip()]
    return visual_lines(v)[:3] if v.get("type") in ("meme", "comic", "chat") else visual_lines(v)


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
    lines = _extra_lines(slide)               # hooks too: reserve carousels sometimes keep their copy in a visual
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
    if look.get("mode") in IMAGE_MODES:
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
