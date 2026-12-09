"""Story carousels: the TikTok/Instagram photo-carousel look (config/story.yaml).

One full-bleed background per slide — a public-domain painting or a gym photo chosen by the slide's mood (a plain
colour only as a last resort) — and centred text in TikTok Sans. Nothing else on the slide: no name, no counter, no
footer, no decoration. The words carry the carousel. After the content comes one CTA slide about the RezenIt app
(two A/B-tested backgrounds) and the caption gets a matching CTA line.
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
    look = _choose_background(settings, memory, creator, car, batch_date, today_looks, attempt)
    cta = choose_cta(settings, car, today_looks)
    if cta:
        look["cta"] = cta
    return look


def choose_cta(settings, car: dict, today_looks: list[dict]) -> dict | None:
    """CTA variant (the one used less today, so A and B alternate) and copy (matched to the carousel's feature)."""
    cfg = settings.story.get("cta") or {}
    if not cfg.get("enabled"):
        return None
    variants = list(cfg.get("variants") or ["A"])
    rng = _rng(car["id"], "cta")
    used = [(lk.get("cta") or {}).get("variant") for lk in today_looks if lk]
    variant = min(variants, key=lambda v: (used.count(v), rng.random()))
    heads = cfg.get("headlines") or {}
    feature = car.get("feature") or (car.get("content") or {}).get("feature")
    lines = cfg.get("caption_lines") or []
    return {"variant": variant, "headline": heads.get(feature) or heads.get("default", ""),
            "caption": lines[rng.randrange(len(lines))] if lines else ""}


def _choose_background(settings, memory, creator: str, car: dict, batch_date: str, today_looks: list[dict],
                       attempt: int = 0) -> dict:
    """Background mode — one painting per slide (art) or one gym photo per slide (photo) — following each
    creator's shares in config/story.yaml, varied across the day. Every carousel gets images; a plain colour
    is only a last resort when neither library has enough bundled files."""
    cfg = settings.story
    ccfg = cfg.get("creators", {}).get(creator, {})
    today = [lk for lk in today_looks if lk and lk.get("mode")]
    need = len(car["content"]["slides"])
    shares = {m: float(ccfg.get(m, 0)) for m in IMAGE_MODES}
    if not sum(shares.values()):
        shares["art"] = 1.0
    total = sum(shares.values())
    n = len(today) + 1
    # The image mode furthest behind its share gets this carousel (ties: the larger share).
    deficit = {m: shares[m] / total * n - sum(1 for lk in today if lk["mode"] == m) for m in IMAGE_MODES}
    order = sorted((m for m in IMAGE_MODES if shares[m] > 0), key=lambda m: (-deficit[m], -shares[m]))
    order += [m for m in IMAGE_MODES if m not in order]          # a mode with share 0 only as a fallback
    if attempt and len(order) > 1 and shares[order[1]] > 0:     # a render retry switches background type
        order[0], order[1] = order[1], order[0]
    usable = [m for m in order if len(available_art(settings, m)) >= need]
    mode = usable[0] if usable else "plain"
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


def caption_lines(settings) -> list[str]:
    return list(((settings.story or {}).get("cta") or {}).get("caption_lines") or [])


def caption_with_credits(caption: str, settings, look: dict, max_len: int = CAPTION_MAX) -> str:
    """Final caption: text, the CTA line, 'Sources:', then a 'Photos:' credit line. Earlier CTA/credit lines are
    replaced, so re-renders never stack them. Credits are required by the licence and the CTA line is fixed, so if
    the total would pass the caption limit the caption text is shortened first; the 'Sources:' block is cut
    (between entries) only if it alone still does not fit. The result is never longer than max_len."""
    base = re.sub(r"\n*Photos: [^\n]*$", "", caption.rstrip())
    m = re.search(r"\n\nSources: [^\n]*$", base)
    text, sources = (base[:m.start()], m.group(0)) if m else (base, "")
    for known in caption_lines(settings):                 # drop an earlier CTA line (re-render)
        text = text.replace("\n\n" + known, "").replace(known, "").rstrip()
    cta_text = ((look or {}).get("cta") or {}).get("caption", "")
    cta = "\n\n" + cta_text if cta_text else ""
    credits = photo_credits(settings, look)
    line = "\n\nPhotos: " + "; ".join(credits) if credits else ""
    if len(line) > max_len:                               # cannot happen with real credits; never exceed the limit
        return _trim(line.strip(), max_len, "; ")
    if len(cta) + len(line) > max_len:
        cta = ""
    if len(sources) > max_len - len(line) - len(cta):     # sources alone do not fit: keep as many entries as fit
        sources = _trim(sources, max_len - len(line) - len(cta), "; ")
    text = _trim(text, max_len - len(cta) - len(line) - len(sources))
    out = (text + cta + sources + line).lstrip()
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
    cfg = settings.story.get("cta") or {}
    if look.get("cta") and cfg.get("enabled"):
        d["cta"] = {**look["cta"], **{k: cfg.get(k, "") for k in ("subline", "store_line", "link_line")}}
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


# ----------------------------------------------------------------------------- CTA slide
CTA_DIR = Path(__file__).resolve().parents[2] / "design" / "cta"

CTA_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1350px; }
body { background: #060a16; color: #fff; font-family: "TikTok Sans", sans-serif; -webkit-font-smoothing: antialiased; }
.slide { position: relative; width: 1080px; height: 1350px; overflow: hidden; background: #060a16; }
.bg { position: absolute; inset: 0; background-size: cover; background-position: center; }
.shade { position: absolute; inset: 0; }
.box { position: absolute; left: 90px; right: 90px; display: flex; flex-direction: column; align-items: center;
  justify-content: safe center; gap: 26px; text-align: center; overflow: hidden; }
.box { text-shadow: 0 1px 3px rgba(0,0,0,.6); }
.cta-head { font-weight: 800; line-height: 1.12; max-width: 880px; text-wrap: balance; }
.cta-sub { font-weight: 500; line-height: 1.32; max-width: 860px; text-wrap: balance; color: #e6ebff; }
.cta-store { font-weight: 700; line-height: 1.2; }
.cta-pill { display: inline-block; padding: 18px 46px; border-radius: 999px; background: #ffffff; color: #0b1020;
  font-weight: 800; text-shadow: none; }
.icon { position: absolute; left: 50%; transform: translateX(-50%); filter: drop-shadow(0 24px 60px rgba(90,120,255,.45)); }
.icon-label { position: absolute; left: 0; right: 0; text-align: center; font-weight: 600; color: #fff; }
.blob { position: absolute; border-radius: 56px; filter: blur(46px); opacity: .55; }
"""

# The RezenIt icon, drawn in vector after the app icon: a dark navy rounded square, a blue→teal ring with a small
# violet notch at the top.
ICON_SVG = """<svg width="{s}" height="{s}" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs><linearGradient id="sq" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#10203f"/><stop offset="1" stop-color="#030712"/></linearGradient>
<linearGradient id="ring" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6d5cff"/><stop offset=".55" stop-color="#4f7dff"/><stop offset="1" stop-color="#5fd0e6"/></linearGradient>
<radialGradient id="glow" cx=".5" cy=".12" r=".22"><stop offset="0" stop-color="#b38cff" stop-opacity=".9"/><stop offset="1" stop-color="#b38cff" stop-opacity="0"/></radialGradient></defs>
<rect x="4" y="4" width="192" height="192" rx="46" fill="url(#sq)"/>
<rect x="4" y="4" width="192" height="192" rx="46" fill="url(#glow)" stroke="#9fb4ff" stroke-opacity=".22" stroke-width="2"/>
<path d="M92 46 A58 58 0 1 0 108 46" fill="none" stroke="url(#ring)" stroke-width="7" stroke-linecap="round"/>
<path d="M100 18 L100 50" stroke="#c9b6ff" stroke-width="4" stroke-linecap="round"/>
</svg>"""


def cta_page_html(design: dict, index: int, total: int) -> str:
    """The final slide: the app's name, one line on what it does and where to get it, over background A or B."""
    c = design["cta"]
    font = (FONTS_DIR / "TikTokSans-Variable.ttf").as_uri()
    text = (f'<h2 class="cta-head" data-fs="76" data-min="48" data-check="text">{esc(c.get("headline", ""))}</h2>'
            f'<p class="cta-sub" data-fs="40" data-min="30" data-check="text">{esc(c.get("subline", ""))}</p>'
            f'<p class="cta-store" data-fs="40" data-min="30" data-check="text">{esc(c.get("store_line", ""))}</p>'
            f'<p><span class="cta-pill" data-fs="40" data-min="30" data-check="text">{esc(c.get("link_line", ""))}</span></p>')
    if c.get("variant") == "A":
        uri = (CTA_DIR / "folder.jpg").as_uri()
        # The screenshot's top half (folder name + RezenIt icon) stays visible; the copy sits on a dark fade below.
        layers = (f'<div class="bg" style="background-image:url(\'{uri}\')"></div>'
                  '<div class="shade" style="background:linear-gradient(180deg, rgba(4,7,16,0) 0%, rgba(4,7,16,0) 40%, '
                  'rgba(4,7,16,.82) 56%, rgba(4,7,16,.94) 100%)"></div>')
        box = f'<div class="box" data-fit-box="1" style="top:720px;bottom:70px">{text}</div>'
    else:
        blobs = "".join(f'<div class="blob" style="left:{x}px;top:{y}px;width:{w}px;height:{w}px;background:{col}"></div>'
                        for x, y, w, col in ((60, 70, 220, "#3b5bdb"), (800, 40, 240, "#5f3dc4"), (-40, 520, 200, "#1c7ed6"),
                                             (880, 560, 220, "#0ca678"), (330, 1180, 260, "#4c6ef5"), (760, 1160, 200, "#7048e8")))
        layers = ('<div class="bg" style="background:radial-gradient(120% 80% at 50% 20%, #17224a 0%, #0a1024 55%, #05070f 100%)">'
                  f'</div>{blobs}<div class="shade" style="background:rgba(5,8,18,.35)"></div>'
                  f'<div class="icon" style="top:150px">{ICON_SVG.format(s=300)}</div>'
                  '<div class="icon-label" style="top:478px;font-size:46px">RezenIt</div>')
        box = f'<div class="box" data-fit-box="1" style="top:590px;bottom:90px">{text}</div>'
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>'
            f'@font-face {{ font-family: "TikTok Sans"; src: url("{font}") format("truetype"); font-weight: 300 900; font-display: block; }}'
            f'{CTA_CSS}</style></head><body>'
            f'<div class="slide cta cta-{esc(str(c.get("variant", "")))}" data-index="{index}" data-total="{total}">{layers}{box}'
            f'</div></body></html>')
