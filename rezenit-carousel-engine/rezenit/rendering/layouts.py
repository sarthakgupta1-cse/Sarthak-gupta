"""HTML for each slide — a clean typographic system.

One grid for every slide: a quiet top line (creator name + page counter), the content block, and a quiet
footer (source + swipe/save line). Big type, generous margins, solid backgrounds, one highlight style,
flat diagrams. No grain, glows, stickers, tilted tiles or cartoon figures.

The 7 design styles are compositions on that grid:
  minimal       one idea, very large type
  cinematic     large type anchored to the bottom, short lines
  meme          setup → punchline (big statement, punchline under a rule) — typography only
  science       headline + a flat diagram or figure
  comic         a short dialogue set as typography (speaker labels, no drawings)
  editorial     magazine feel: label, rule, serif-friendly headline, body in a narrower measure
  experimental  oversized headline with one highlighted phrase and a note set off by an accent bar
"""
from __future__ import annotations

import hashlib
import html
import random
import re

from . import illustrations as ill
from .look import counter_text, default_look

esc = html.escape


def rich(text: str) -> str:
    """[[highlight]] → <mark>, **bold** → <strong>, newlines → <br>. Escapes everything else."""
    t = esc(text or "")
    t = re.sub(r"\[\[(.+?)\]\]", r"<mark>\1</mark>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t.replace("\n", "<br>")


def plain(text: str) -> str:
    return re.sub(r"\[\[|\]\]|\*\*", "", text or "")


def seed_rng(*parts) -> random.Random:
    return random.Random(int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def look_of(design: dict) -> dict:
    return design.get("look") or default_look(design)


def _t(cls: str, text: str, fs: int, mn: int = 28, tag: str = "div") -> str:
    return f'<{tag} class="{cls}" data-fs="{fs}" data-min="{mn}" data-check="text">{rich(text)}</{tag}>'


# ----------------------------------------------------------------------------- visuals
def checklist_html(items: list[str], numbered: bool = False) -> str:
    lis = []
    for i, it in enumerate(items[:5], 1):
        mark = f'<span class="num">{i:02d}</span>' if numbered else '<span class="dot"></span>'
        lis.append(f'<li>{mark}<span class="li-text" data-fs="44" data-min="28" data-check="text">{rich(it)}</span></li>')
    return f'<ul class="checklist{" numbered" if numbered else ""}">{"".join(lis)}</ul>'


def _rows(items: list[tuple[str, str]], cls: str = "steps") -> str:
    """Label/text rows (timeline, habit loop, dialogue)."""
    out = []
    for label, text in items:
        out.append(f'<div class="row"><div class="row-label" data-check="text">{esc(label)}</div>'
                   f'<div class="row-text" data-fs="42" data-min="28" data-check="text">{rich(text)}</div></div>')
    return f'<div class="{cls}">{"".join(out)}</div>'


def visual_html(v: dict, p: dict, style: str, slide: dict, look: dict | None = None) -> str:
    t = (v or {}).get("type", "none")
    s = lambda x: str(x or "").strip()  # noqa: E731
    if t == "big_number":
        return (f'<div class="bignum"><div class="bignum-value" data-fs="260" data-min="44" data-check="text">{esc(s(v.get("value")))}</div>'
                f'<div class="bignum-label" data-fs="38" data-min="28" data-check="text">{rich(v.get("label", ""))}</div></div>')
    if t == "checklist":
        items = v.get("items") or []
        return checklist_html(items, numbered=style in ("science", "editorial")) if items and not slide.get("bullets") else ""
    if t == "habit_loop":
        return _rows([(k.upper(), s(v.get(k))) for k in ("cue", "routine", "reward") if s(v.get(k))])
    if t == "wave":
        return ill.wave(v.get("start", ""), v.get("peak", ""), v.get("end", ""), p)
    if t == "donut":
        try:
            return (f'<div class="donut-wrap">{ill.donut(float(v.get("percent", 0)), p)}'
                    f'<div class="donut-label" data-fs="38" data-min="28" data-check="text">{rich(v.get("label", ""))}</div></div>')
        except (TypeError, ValueError):
            return ""
    if t == "bar_chart":
        return ill.bar_chart(v.get("bars") or [], v.get("unit", ""), p)
    if t == "comparison":
        def col(title, items, cls):
            return (f'<div class="cmp-col {cls}"><div class="cmp-title" data-check="text">{esc(plain(title))}</div>'
                    + "".join(f'<div class="cmp-item" data-fs="38" data-min="28" data-check="text">{rich(i)}</div>'
                              for i in (items or [])[:4]) + "</div>")
        return f'<div class="comparison">{col(v.get("left_title", ""), v.get("left"), "left")}{col(v.get("right_title", ""), v.get("right"), "right")}</div>'
    if t == "timeline":
        rows = []
        for st in (v.get("steps") or [])[:5]:
            label, text = (st.get("label", ""), st.get("text", "")) if isinstance(st, dict) else ("", str(st))
            rows.append((s(label), s(text)))
        return _rows(rows, "steps timeline")
    if t == "chain":
        nodes = [n for n in (v.get("nodes") or []) if isinstance(n, str) and n.strip()][:5]
        return _rows([(f"{i:02d}", n) for i, n in enumerate(nodes, 1)], "steps chain")
    if t == "quote":
        return f'<blockquote class="quote" data-fs="54" data-min="34" data-check="text">{rich(v.get("text", ""))}</blockquote>'
    if t == "meme":
        lines = [x for x in (s(v.get("top")), s(v.get("bottom"))) if x]
        return "".join(_t("punch" + (" setup" if i == 0 and len(lines) > 1 else ""), x, 50, 30) for i, x in enumerate(lines))
    if t == "comic":
        panels = [x for x in (v.get("panels") or []) if isinstance(x, dict) and s(x.get("bubble"))][:3]
        return _rows([("—", s(pn.get("bubble"))) for pn in panels], "steps dialogue")
    return ""                                   # "icon" and unknown types: nothing (no clip-art)


# ----------------------------------------------------------------------------- chrome
def topbar(slide: dict, total: int, look: dict, name: str = "") -> str:
    left = f'<span class="sig" data-check="text">{esc(name)}</span>' if name else '<span class="sig empty"></span>'
    return left + f'<span class="counter">{counter_text(look, slide["index"], total)}</span>'


def slide_classes(look: dict, design: dict) -> str:
    cls = [f"align-{look.get('align', 'left')}", f"vpos-{look.get('vpos', 'center')}",
           f"hl-{'marker' if look.get('highlight') == 'marker' else 'color'}"]
    if design["palette"].get("light_surface"):
        cls.append("surface-light")
    return " ".join(cls)


def footer(slide: dict) -> str:
    left = f'<div class="sources" data-check="text">Source: {esc(slide["sources_line"])}</div>' if slide.get("sources_line") else "<div></div>"
    if slide.get("cta_note"):
        right = f'<div class="cta-note" data-check="text">{rich(slide["cta_note"])}</div>'
    elif slide["role"] == "hook":
        right = f'<div class="swipe" data-check="text">Swipe {ill.icon("arrow", 30, "currentColor", 2.2)}</div>'
    else:
        right = ""
    return left + right


# ----------------------------------------------------------------------------- value slides
HEAD = {"minimal": 144, "cinematic": 132, "meme": 136, "science": 116, "comic": 116, "editorial": 124, "experimental": 136}
HEAVY = {"wave", "comparison", "timeline", "bar_chart", "chain", "donut", "big_number", "habit_loop", "comic"}


def value_slide(slide: dict, car: dict, design: dict, style: str) -> str:
    p = design["palette"]
    n = slide["total"]
    v = slide.get("visual") or {"type": "none"}
    vtype = v.get("type", "none")
    hook = slide["role"] == "hook"
    look = look_of(design)
    style = style if style in HEAD else "minimal"

    size = HEAD[style]
    words = len(plain(slide.get("headline", "")).split())
    if hook:
        size = int(size * 1.08)
    if vtype in HEAVY or slide.get("bullets"):
        size = int(size * 0.72)
    elif words > 12:
        size = int(size * 0.86)
    size = max(60, size)

    headline = (f'<h1 class="headline" data-fs="{size}" data-min="44" data-check="text">{rich(slide["headline"])}</h1>')
    kicker = _t("kicker", plain(slide.get("kicker", "")), 28, 24) if slide.get("kicker") else ""
    body = _t("body", slide["body"], 48, 28, "p") if slide.get("body") else ""
    bullets = slide.get("bullets") or []
    if vtype == "checklist" and not bullets:
        bullets = v.get("items") or []
    bullets_html = checklist_html(bullets, numbered=style in ("science", "editorial")) if bullets else ""
    visual = "" if vtype == "checklist" else visual_html(v, p, style, slide, look)
    vis_block = f'<div class="visual v-{vtype}">{visual}</div>' if visual else ""

    if style == "editorial":
        content = f'{kicker}<div class="rule"></div>{headline}<div class="measure">{body}{bullets_html}</div>{vis_block}'
    elif style == "meme":
        content = f'{kicker}{headline}<div class="rule short"></div>{vis_block}{body}{bullets_html}'
    elif style == "experimental":
        note = f'<div class="note">{body}</div>' if body else ""
        content = f'{kicker}{headline}{note}{bullets_html}{vis_block}'
    else:
        content = f'{kicker}{headline}{body}{bullets_html}{vis_block}'

    fill = "hook-fill" if hook and look.get("hook") == "solid" else ""
    name = design.get("display_name") or design.get("creator", "").title()
    return f'''<div class="slide style-{style} role-{slide["role"]} {slide_classes(look, design)} {fill}" data-index="{slide["index"]}" data-total="{n}">
  <div class="frame">
    <div class="topbar">{topbar(slide, n, look, name)}</div>
    <div class="content" data-fit-box="1">{content}</div>
    <div class="footer">{footer(slide)}</div>
  </div>
</div>'''
