"""HTML for each slide: 7 design styles × creator identity, plus 4 promo-slide layouts."""
from __future__ import annotations

import hashlib
import html
import random
import re

from ..config import ASSETS_DIR
from . import illustrations as ill
from .look import counter_text, default_look

esc = html.escape


def rich(text: str) -> str:
    """[[highlight]] → <mark>, **bold** → <strong>, newlines → <br>. Escapes everything else."""
    t = esc(text or "")
    t = re.sub(r"\[\[(.+?)\]\]", r"<mark>\1</mark>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t.replace("\n", "<br>")


def seed_rng(*parts) -> random.Random:
    return random.Random(int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


# ----------------------------------------------------------------------------- visuals
def checklist_html(items: list[str], numbered: bool = False) -> str:
    lis = []
    for i, it in enumerate(items, 1):
        mark = f'<span class="num">{i:02d}</span>' if numbered else f'<span class="tick">{ill.icon("check", 34, "currentColor", 2.6)}</span>'
        lis.append(f'<li data-check="text">{mark}<span class="li-text">{rich(it)}</span></li>')
    return f'<ul class="checklist{" numbered" if numbered else ""}">{"".join(lis)}</ul>'


def visual_html(v: dict, p: dict, style: str, slide: dict, look: dict | None = None) -> str:
    t = (v or {}).get("type", "none")
    if t == "big_number":
        return (f'<div class="bignum"><div class="bignum-value" data-fs="230" data-check="text">{esc(str(v.get("value", "")))}</div>'
                f'<div class="bignum-label" data-fs="34" data-check="text">{rich(v.get("label", ""))}</div></div>')
    if t == "checklist":
        items = v.get("items") or []
        return checklist_html(items, numbered=style in ("science", "editorial")) if items and not slide.get("bullets") else ""
    if t == "habit_loop":
        return ill.habit_loop(v.get("cue", ""), v.get("routine", ""), v.get("reward", ""), p)
    if t == "wave":
        return ill.wave(v.get("start", ""), v.get("peak", ""), v.get("end", ""), p)
    if t == "donut":
        try:
            return f'<div class="donut-wrap">{ill.donut(float(v.get("percent", 0)), p)}<div class="donut-label" data-check="text">{rich(v.get("label", ""))}</div></div>'
        except (TypeError, ValueError):
            return ""
    if t == "bar_chart":
        return ill.bar_chart(v.get("bars") or [], v.get("unit", ""), p)
    if t == "comparison":
        def col(title, items, cls):
            return (f'<div class="cmp-col {cls}"><div class="cmp-title" data-check="text">{rich(title)}</div>'
                    + "".join(f'<div class="cmp-item" data-check="text">{rich(i)}</div>' for i in (items or [])[:4]) + "</div>")
        return f'<div class="comparison">{col(v.get("left_title", ""), v.get("left"), "left")}{col(v.get("right_title", ""), v.get("right"), "right")}</div>'
    if t == "timeline":
        steps = []
        for st in (v.get("steps") or [])[:5]:
            label, text = (st.get("label", ""), st.get("text", "")) if isinstance(st, dict) else ("", str(st))
            steps.append(f'<div class="tl-step"><div class="tl-dot"></div><div class="tl-label" data-check="text">{esc(str(label))}</div>'
                         f'<div class="tl-text" data-check="text">{rich(str(text))}</div></div>')
        return f'<div class="timeline">{"".join(steps)}</div>'
    if t == "chain":
        nodes = [n for n in (v.get("nodes") or []) if isinstance(n, str)][:5]
        parts = []
        for i, n in enumerate(nodes):
            parts.append(f'<div class="chain-node" data-check="text">{rich(n)}</div>')
            if i < len(nodes) - 1:
                parts.append(f'<div class="chain-arrow">{ill.icon("arrow_down", 40, "currentColor", 2.2)}</div>')
        return f'<div class="chain">{"".join(parts)}</div>'
    if t == "quote":
        return f'<blockquote class="quote" data-check="text">“{rich(v.get("text", ""))}”</blockquote>'
    if t == "icon":
        return f'<div class="icon-wrap">{ill.icon(v.get("name", "spark"), 220, p["accent"], 1.3)}</div>'
    if t == "meme":
        return meme_html(v, p, slide, look)
    if t == "comic":
        return comic_html(v, p, look)
    return ""


def meme_html(v: dict, p: dict, slide: dict, look: dict | None = None) -> str:
    expr = v.get("expression", "neutral")
    sc = ill.scene(v.get("scene", "none"), p)
    prop = "phone" if v.get("scene") in ("phone", "bed") else "none"
    top = f'<div class="meme-cap top" data-check="text" data-fs="46">{rich(v.get("top", ""))}</div>' if v.get("top") else ""
    bottom = f'<div class="meme-cap bottom" data-check="text" data-fs="46">{rich(v.get("bottom", ""))}</div>' if v.get("bottom") else ""
    return (f'<div class="meme">{top}<div class="meme-stage">{sc}{ill.character(expr, "A", p, prop, 1.15, look)}</div>{bottom}</div>')


def comic_html(v: dict, p: dict, look: dict | None = None) -> str:
    panels = [x for x in (v.get("panels") or []) if isinstance(x, dict)][:3]
    out = []
    for i, pn in enumerate(panels):
        who = "B" if str(pn.get("who", "A")).upper() == "B" else "A"
        out.append(f'<div class="panel"><div class="bubble" data-check="text" data-fs="34">{rich(pn.get("bubble", ""))}</div>'
                   f'<div class="panel-char">{ill.character(pn.get("expression", "neutral"), who, p, "none", 0.62, look)}</div></div>')
    return f'<div class="comic panels-{len(out)}">{"".join(out)}</div>'


# ----------------------------------------------------------------------------- value slides
DECO_LAYERS = {"grain": "film-grain", "grid": "graph-grid", "dots": "dot-matrix", "halftone": "halftone",
               "glow": "ember-glow", "blobs": "soft-blobs", "streak": "light-streak", "vignette": "vignette",
               "letterbox": "letterbox", "gradient": "dusk-gradient", "waves": "signal-lines"}
STYLE_LAYERS = {"cinematic": ["ember-glow", "vignette"], "science": ["scan-glow"], "experimental": ["halftone"],
                "comic": ["halftone"], "minimal": [], "meme": [], "editorial": []}


def look_of(design: dict) -> dict:
    return design.get("look") or default_look(design)


def topbar(slide: dict, total: int, look: dict) -> str:
    kicker = esc(slide.get("kicker") or "")
    left = f'<span class="sig">{kicker}</span>' if kicker else '<span class="sig empty"></span>'
    text = counter_text(look, slide["index"], total)
    if look.get("counter") == "bar":
        pct = 100 * slide["index"] / total
        right = f'<span class="counter counter-bar"><i><b style="width:{pct:.0f}%"></b></i>{text}</span>'
    else:
        right = f'<span class="counter">{text}</span>'
    return left + right


def deco_html(look: dict, slide: dict, rng: random.Random) -> str:
    out = []
    if "watermark" in look["deco"]:
        out.append(f'<div class="layer wm-layer">{slide["index"]:02d}</div>')
    if "stars" in look["deco"]:
        for _ in range(4):
            out.append(f'<div class="star-mark" style="left:{rng.randint(4, 92)}%;top:{rng.randint(4, 92)}%;'
                       f'transform:rotate({rng.randint(0, 40)}deg) scale({rng.uniform(.6, 1.3):.2f})">✦</div>')
    return "".join(out)


def slide_classes(look: dict, design: dict) -> str:
    cls = [f"frame-{look['frame']}", f"align-{look['align']}", f"vpos-{look['vpos']}", f"hl-{look['highlight']}",
           f"kick-{look['kicker']}"] + [f"deco-{d}" for d in look["deco"]]
    if look["frame"] == "card":
        cls.append("on-card")
    if design["palette"].get("light_surface"):
        cls.append("surface-light")
    return " ".join(cls)


def background_layers(look: dict, style: str, p: dict, rng: random.Random) -> str:
    names = STYLE_LAYERS.get(style, [])[:1] + [DECO_LAYERS[d] for d in look["deco"] if d in DECO_LAYERS]
    return ill.background(list(dict.fromkeys(names)), p, rng)


def value_slide(slide: dict, car: dict, design: dict, style: str) -> str:
    p = design["palette"]
    n = slide["total"]
    rng = seed_rng(car["id"], slide["index"])
    v = slide.get("visual") or {"type": "none"}
    vtype = v.get("type", "none")
    hook = slide["role"] == "hook"
    look = look_of(design)
    head_size = {"minimal": 112, "cinematic": 104, "meme": 64, "science": 76, "comic": 60, "editorial": 92,
                 "experimental": 86}[style]
    if hook:
        head_size = int(head_size * 1.1)
    if vtype in ("habit_loop", "wave", "comparison", "timeline", "bar_chart", "comic", "meme", "chain", "donut", "big_number"):
        head_size = int(head_size * 0.78)
    head_size = max(52, int(head_size * look.get("scale", 1.0)))   # never start near the 44px readability floor
    body_size = design["typography"]["body_size"]

    headline = f'<h1 class="headline" data-fs="{head_size}" data-min="44" data-check="text">{rich(slide["headline"])}</h1>'
    body = f'<p class="body" data-fs="{body_size}" data-min="28" data-check="text">{rich(slide["body"])}</p>' if slide.get("body") else ""
    bullets = slide.get("bullets") or []
    if vtype == "checklist" and not bullets:
        bullets = v.get("items") or []
    bullets_html = checklist_html(bullets, numbered=style in ("science", "editorial")) if bullets else ""
    visual = "" if vtype == "checklist" else visual_html(v, p, style, slide, look)
    vis_block = f'<div class="visual v-{vtype}">{visual}</div>' if visual else ""

    if style == "meme" and vtype not in ("meme", "comic"):
        if hook:
            vis_block = f'<div class="visual v-meme">{meme_html({"expression": rng.choice(["smug", "tired", "shocked", "determined"]), "scene": "none"}, p, slide, look)}</div>'
        else:
            # Text-led meme card: big caption, punchline body in a contrasting strip, no repeated mascot.
            headline = headline.replace('data-fs="%d"' % head_size, 'data-fs="%d"' % int(head_size * 1.45))
            if body:
                body = body.replace('class="body"', 'class="body meme-punch"')
    if style == "comic" and vtype not in ("comic", "meme"):
        bubble_text = slide.get("body") or ""
        body = ""
        vis_block = ('<div class="visual v-comic"><div class="comic panels-1"><div class="panel solo">'
                     + (f'<div class="bubble" data-check="text" data-fs="36">{rich(bubble_text)}</div>' if bubble_text else "")
                     + f'<div class="panel-char">{ill.character(rng.choice(["calm", "determined", "neutral"]), "A", p, "none", 0.8, look)}</div></div></div>'
                     + (f'{vis_inner}' if (vis_inner := visual) else "") + '</div>')

    if style == "experimental":
        words = re.split(r"(\s+)", slide["headline"])
        tiles = []
        # Highlight tiles always use accent/highlight with on-accent text (both tuned for contrast per creator).
        colors = [("var(--accent)", "var(--on-accent)"), ("var(--highlight)", "var(--on-highlight)")]
        for w in words:
            if not w.strip():
                continue
            hl = w.startswith("[[") or w.endswith("]]") or "[[" in w
            clean = re.sub(r"\[\[|\]\]", "", w)
            rot = rng.uniform(-3.5, 3.5)
            bg, fg = rng.choice(colors) if hl else ("transparent", "inherit")
            cls = "tile hl" if hl else "tile"
            tiles.append(f'<span class="{cls}" style="--rot:{rot:.1f}deg;--tile-bg:{bg};--tile-fg:{fg}">{esc(clean)}</span>')
        headline = f'<h1 class="headline collage" data-fs="{head_size}" data-min="44" data-check="text">{" ".join(tiles)}</h1>'

    content = f'<div class="kicker-line"></div>{headline}{body}{bullets_html}{vis_block}'
    if style == "editorial":
        content = (f'<div class="ed-rule"></div>{headline}<div class="ed-cols">{body}{bullets_html}</div>{vis_block}')
    if style == "meme":
        content = f'{headline}{vis_block}{body}{bullets_html}' if (hook or vtype in ("meme", "comic")) else \
            f'<div class="kicker-line"></div>{headline}{body}{bullets_html}{vis_block}'
    if style == "comic":
        content = f'<div class="narration">{headline}</div>{vis_block}{bullets_html}'

    footer_left = f'<div class="sources" data-check="text">Source: {esc(slide["sources_line"])}</div>' if slide.get("sources_line") else "<div></div>"
    footer_right = ""
    if slide.get("cta_note"):
        footer_right = f'<div class="cta-note" data-check="text">{rich(slide["cta_note"])}</div>'
    elif hook:
        footer_right = f'<div class="swipe" data-check="text">Swipe {ill.icon("arrow", 34, "currentColor", 2.2)}</div>'

    bg_layers = background_layers(look, style, p, rng)
    extras = deco_html(look, slide, rng)
    return f'''<div class="slide style-{style} role-{slide["role"]} {slide_classes(look, design)}" data-index="{slide["index"]}" data-total="{n}">
  <div class="bgwrap">{bg_layers}{extras}</div>
  <div class="frame">
    <div class="topbar">{topbar(slide, n, look)}</div>
    <div class="content" data-fit-box="1">{content}</div>
    <div class="footer">{footer_left}{footer_right}</div>
  </div>
</div>'''


# ----------------------------------------------------------------------------- promo slide
FEATURE_SCREEN = {
    "blocker": lambda p: f'<div class="ui-center">{ill.icon("lock", 150, p["accent"], 1.4)}<div class="ui-big">30:00</div><div class="ui-small">Cooldown before the blocker turns off</div></div>',
    "cooldown": lambda p: f'<div class="ui-ring"><svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="84" fill="none" stroke="{p["bg2"]}" stroke-width="16"/><circle cx="100" cy="100" r="84" fill="none" stroke="{p["accent"]}" stroke-width="16" stroke-dasharray="380 528" stroke-linecap="round" transform="rotate(-90 100 100)"/></svg><div class="ui-big">30:00</div></div><div class="ui-small">Impulse cooldown</div>',
    "accountability": lambda p: f'<div class="ui-chat"><div class="msg in"></div><div class="msg out"></div><div class="msg in short"></div></div><div class="ui-row">{ill.icon("users", 80, p["accent"], 1.6)}<span class="ui-small">1-on-1 partner chat</span></div>',
    "combined_streak": lambda p: f'<div class="ui-center">{ill.icon("flame", 160, p["accent"], 1.4)}<div class="ui-avatars"><i></i><i></i></div><div class="ui-small">One streak. Two people.</div></div>',
    "panic_button": lambda p: '<div class="ui-center"><div class="ui-panic"><span>PANIC</span></div><div class="ui-small">Tools for the moment it hits</div></div>',
    "ai_coach": lambda p: f'<div class="ui-row head">{ill.icon("spark", 60, p["accent"], 1.6)}<span class="ui-small strong">Rizz · AI coach</span></div><div class="ui-chat"><div class="msg in"></div><div class="msg out"></div><div class="msg in"></div><div class="msg out short"></div></div>',
    "journal": lambda p: f'<div class="ui-row head">{ill.icon("pen", 60, p["accent"], 1.6)}<span class="ui-small strong">Journal</span></div><div class="ui-lines"><i></i><i></i><i></i><i></i><i class="short"></i></div>',
    "audio_program": lambda p: f'<div class="ui-center">{ill.icon("wave", 170, p["accent"], 1.4)}<div class="ui-play"></div><div class="ui-small">Guided audio program</div></div>',
    "daily_guides": lambda p: '<div class="ui-cards"><div></div><div></div><div></div></div><div class="ui-small">Daily guides</div>',
    "community": lambda p: '<div class="ui-center"><div class="ui-avatars many"><i></i><i></i><i></i><i></i></div><div class="ui-chat"><div class="msg in"></div><div class="msg out short"></div></div><div class="ui-small">Anonymous community</div></div>',
    "discreet": lambda p: '<div class="ui-grid"><i></i><i></i><i></i><i class="plain"></i><i></i><i></i></div><div class="ui-small">Discreet icon</div>',
}


def promo_slide(slide: dict, car: dict, design: dict, layout: str) -> str:
    p = design["palette"]
    rng = seed_rng(car["id"], "cta")
    feature = slide["feature"]
    logo = (ASSETS_DIR / "logo-t.png").as_uri()
    mark = (ASSETS_DIR / "mark-t.png").as_uri()
    stores = ('<div class="stores"><span class="store" data-check="text">App Store</span>'
              '<span class="store" data-check="text">Google Play</span></div>')
    head = f'<h1 class="headline" data-fs="{96 if layout == "poster" else 78}" data-min="44" data-check="text">{rich(slide["headline"])}</h1>'
    sub = f'<p class="body" data-fs="38" data-min="28" data-check="text">{rich(slide["subline"])}</p>'
    dl = f'<div class="download" data-check="text">{esc(slide["download_line"])}</div>'
    chip = f'<div class="feature-chip" data-check="text">{esc(slide["feature_name"])}</div>'
    safety = f'<div class="safety" data-check="text">{esc(slide.get("safety_line", ""))}</div>'
    screen = FEATURE_SCREEN.get(feature, FEATURE_SCREEN["daily_guides"])(p)
    phone = f'<div class="phone"><div class="notch"></div><div class="screen">{screen}</div></div>'
    look = look_of(design)
    bg = background_layers(look, "cinematic", p, rng)
    brand = f'<div class="brandrow"><img class="mark" src="{mark}" alt=""><span class="brandname" data-check="text">{esc(slide["brand"])}</span></div>'
    if layout == "phone":
        inner = f'<div class="cta-phone">{brand}{chip}{head}{sub}<div class="cta-bottom">{phone}<div class="cta-side">{dl}{stores}</div></div></div>'
    elif layout == "split" and feature in ("audio_program", "daily_guides"):
        art = (ASSETS_DIR / "app.jpg").as_uri()
        inner = f'<div class="cta-split"><div class="split-art"><img src="{art}" alt=""></div><div class="split-text">{brand}{chip}{head}{sub}{dl}{stores}</div></div>'
    elif layout == "ticket":
        inner = f'<div class="cta-ticket"><div class="ticket">{brand}{chip}{head}{sub}<div class="ticket-cut"></div>{dl}{stores}</div></div>'
    else:  # poster
        inner = f'<div class="cta-poster"><img class="logo-big" src="{logo}" alt="">{head}{sub}{chip}{dl}{stores}</div>'
    promo_cls = " ".join(c for c in slide_classes(look, design).split() if not c.startswith(("frame-", "align-", "vpos-")) and c != "on-card")
    return f'''<div class="slide promo layout-{layout} role-cta {promo_cls}" data-index="{slide["index"]}" data-total="{slide["total"]}">
  <div class="bgwrap">{bg}</div>
  <div class="frame"><div class="topbar"><span class="sig empty"></span>{topbar(dict(slide, kicker=""), slide["total"], look).split('</span>', 1)[1]}</div>
  <div class="content" data-fit-box="1">{inner}</div><div class="footer">{safety}</div></div>
</div>'''


PROMO_LAYOUTS = ["phone", "poster", "ticket", "split"]


def promo_layout_for(car: dict, offset: int = 0) -> str:
    feature = car["feature"]
    options = PROMO_LAYOUTS if feature in ("audio_program", "daily_guides") else PROMO_LAYOUTS[:3]
    return options[(car["sequence_number"] + offset) % len(options)]
