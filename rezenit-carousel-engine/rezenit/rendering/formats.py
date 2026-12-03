"""Text-first carousel formats (no illustrations, no charts).

  notes (Sarthak):  notes · thread · typewriter · bold · index-card
  chat  (Shalini 2): chat · qa · letter · sticky · quote-card

Any slide can be rendered in any variant: visuals written for the illustrated formats (checklists,
comparisons, timelines, comic panels…) are flattened into plain lines or chat messages, so reserve
carousels work here too. Each carousel's look (palette, fonts, highlight style, counter, label style,
alignment, scale, background texture) still changes per carousel.
"""
from __future__ import annotations

import html

from . import illustrations as ill
from .layouts import look_of, rich, seed_rng, topbar

esc = html.escape
FORMATS = {"notes": ["notes", "thread", "typewriter", "bold", "index-card"],
           "chat": ["chat", "qa", "letter", "sticky", "quote-card"]}
TEXTURES = {"grain": "film-grain", "dots": "dot-matrix", "grid": "graph-grid", "blobs": "soft-blobs",
            "gradient": "dusk-gradient", "glow": "scan-glow"}


# ----------------------------------------------------------------------------- flattening
def visual_lines(v: dict) -> list[str]:
    """Plain-text lines for any illustrated visual (used by the text-first formats)."""
    t = (v or {}).get("type", "none")
    s = lambda x: str(x or "").strip()  # noqa: E731
    if t == "checklist":
        return [s(i) for i in v.get("items") or [] if s(i)]
    if t == "comparison":
        out = []
        for side in ("left", "right"):
            items = [s(i) for i in v.get(side) or [] if s(i)]
            if items:
                title = s(v.get(f"{side}_title"))
                out.append(f"{title}: {'; '.join(items)}" if title else "; ".join(items))
        return out
    if t == "timeline":
        return [f"{s(st.get('label'))} — {s(st.get('text'))}" if isinstance(st, dict) else s(st)
                for st in v.get("steps") or []]
    if t == "chain":
        nodes = [s(n) for n in v.get("nodes") or [] if s(n)]
        return [" → ".join(nodes)] if nodes else []
    if t == "habit_loop":
        return [f"{k.title()}: {s(v.get(k))}" for k in ("cue", "routine", "reward") if s(v.get(k))]
    if t == "wave":
        return [" → ".join(s(v.get(k)) for k in ("start", "peak", "end") if s(v.get(k)))]
    if t == "quote":
        return [s(v.get("text"))] if s(v.get("text")) else []
    if t == "meme":
        return [s(v.get(k)) for k in ("top", "bottom") if s(v.get(k))]
    if t == "comic":
        return [s(p.get("bubble")) for p in v.get("panels") or [] if isinstance(p, dict) and s(p.get("bubble"))]
    if t == "bar_chart":
        return [f"{s(b.get('label'))}: {b.get('value')}{s(v.get('unit'))}" for b in v.get("bars") or [] if isinstance(b, dict)]
    if t == "donut":
        return [f"{v.get('percent')}% — {s(v.get('label'))}"]
    if t == "chat":
        return [s(m.get("text")) for m in v.get("messages") or [] if isinstance(m, dict) and s(m.get("text"))]
    return []


def lines_of(slide: dict) -> list[str]:
    v = slide.get("visual") or {}
    extra = [] if v.get("type") == "big_number" else visual_lines(v)
    seen = {x.strip().lower() for x in slide.get("bullets") or []}
    return list(slide.get("bullets") or []) + [x for x in extra if x and x.strip().lower() not in seen]


def messages_of(slide: dict) -> list[dict]:
    """Chat messages: the slide's own, else comic panels (A = you, B = me), else body/bullets as replies."""
    v = slide.get("visual") or {}
    if v.get("type") == "chat":
        out = [{"from": "you" if str(m.get("from", "me")).lower() in ("you", "them", "reader") else "me",
                "text": str(m.get("text", "")).strip()} for m in v.get("messages") or [] if isinstance(m, dict)]
        return [m for m in out if m["text"]]
    if v.get("type") == "comic":
        return [{"from": "you" if str(p.get("who", "A")).upper() == "A" else "me", "text": str(p.get("bubble", "")).strip()}
                for p in v.get("panels") or [] if isinstance(p, dict) and str(p.get("bubble", "")).strip()]
    out = [{"from": "me", "text": slide["body"]}] if slide.get("body") else []
    return out + [{"from": "me", "text": x} for x in lines_of(slide)]


# ----------------------------------------------------------------------------- pieces
def _t(cls: str, text: str, fs: int, mn: int = 28, tag: str = "div") -> str:
    return f'<{tag} class="{cls}" data-fs="{fs}" data-min="{mn}" data-check="text">{rich(text)}</{tag}>'


def _headline(slide: dict, size: int, look: dict, cls: str = "headline") -> str:
    fs = max(52, int(size * (1.12 if slide["role"] == "hook" else 1.0) * look.get("scale", 1.0)))
    return f'<h1 class="{cls}" data-fs="{fs}" data-min="44" data-check="text">{rich(slide["headline"])}</h1>'


def _list(items: list[str], mark: str = "—", fs: int = 38) -> str:
    if not items:
        return ""
    lis = "".join(f'<li><span class="lm">{mark}</span><span class="li-text" data-fs="{fs}" data-min="28" '
                  f'data-check="text">{rich(i)}</span></li>' for i in items[:6])
    return f'<ul class="flist">{lis}</ul>'


def _bignum(slide: dict) -> str:
    v = slide.get("visual") or {}
    if v.get("type") != "big_number":
        return ""
    return (f'<div class="bignum"><div class="bignum-value" data-fs="200" data-min="44" data-check="text">{esc(str(v.get("value", "")))}</div>'
            f'<div class="bignum-label" data-fs="34" data-min="28" data-check="text">{rich(v.get("label", ""))}</div></div>')


def _monogram(name: str) -> str:
    return f'<span class="mono-av">{esc(name[:1].upper())}</span>'


# ----------------------------------------------------------------------------- notes variants
def notes_variant(variant: str, slide: dict, look: dict, name: str) -> str:
    body = _t("fbody", slide["body"], 52 if variant == "bold" else 50) if slide.get("body") else ""
    items = lines_of(slide)
    big = _bignum(slide)
    if variant == "thread":
        posts = [_headline(slide, 78, look, "headline post-text")]
        if slide.get("body"):
            posts.append(_t("post-text", slide["body"], 46))
        if items:
            posts.append(_list(items, "•", 44))
        if big:
            posts.insert(1, big)
        cards = "".join(f'<div class="post fcard"><div class="post-head">{_monogram(name)}'
                        f'<span class="post-name" data-check="text">{esc(name)}</span></div>{p}</div>' for p in posts[:3])
        return f'<div class="thread">{cards}</div>'
    if variant == "typewriter":
        return f'{_headline(slide, 100, look)}{big}{body}{_list(items, ">", 44)}'
    if variant == "bold":
        return f'{_headline(slide, 150, look, "headline bold-head")}{big}{body}{_list(items, "■", 50)}'
    if variant == "index-card":
        return (f'<div class="icard fcard"><div class="icard-rule"></div>{_headline(slide, 92, look)}{big}{body}'
                f'{_list(items, "□", 46)}</div>')
    return f'{_headline(slide, 112, look, "headline note-title")}<div class="note-rule"></div>{big}{body}{_list(items, "—", 48)}'


# ----------------------------------------------------------------------------- chat variants
def chat_variant(variant: str, slide: dict, look: dict, name: str) -> str:
    msgs = messages_of(slide)
    big = _bignum(slide)
    if variant == "qa":
        cards = "".join(f'<div class="qa-card fcard {m["from"]}"><span class="qa-tag">{"Q" if m["from"] == "you" else "A"}</span>'
                        f'{_t("qa-text", m["text"], 46)}</div>' for m in msgs[:4])
        return f'{_headline(slide, 96, look)}{big}<div class="qa">{cards}</div>'
    if variant == "letter":
        paras = "".join(_t("fbody letter-p" + (" asked" if m["from"] == "you" else ""), m["text"], 44, tag="p") for m in msgs[:4])
        return (f'<div class="letter fcard"><div class="hand" data-fs="58" data-min="34" data-check="text">Dear you,</div>'
                f'{_headline(slide, 84, look)}{big}{paras}<div class="hand sign" data-fs="54" data-min="34" data-check="text">— {esc(name.split()[0])}</div></div>')
    if variant == "sticky":
        notes = "".join(f'<div class="sticky fcard s{i % 3}">{_t("sticky-text", m["text"], 42)}</div>'
                        for i, m in enumerate(msgs[:4]))
        return f'{_headline(slide, 96, look)}{big}<div class="stickies n{min(len(msgs), 4)}">{notes}</div>'
    if variant == "quote-card":
        rest = "".join(_t("fbody qc-p", m["text"], 48, tag="p") for m in msgs[:4])
        return f'<div class="qc-mark">“</div>{_headline(slide, 116, look, "headline qc-head")}{big}<div class="qc-rule"></div>{rest}'
    bubbles = "".join(f'<div class="bubble-row {m["from"]}"><div class="bubble {m["from"]}" data-fs="46" data-min="28" '
                      f'data-check="text">{rich(m["text"])}</div></div>' for m in msgs[:5])
    head = (f'<div class="chat-head">{_monogram(name)}<span class="post-name" data-check="text">{esc(name.split()[0])}</span></div>')
    return f'{head}{_headline(slide, 88, look, "headline chat-title")}{big}<div class="chat">{bubbles}</div>'


# ----------------------------------------------------------------------------- slide
def format_slide(slide: dict, car: dict, design: dict, variant: str) -> str:
    fmt = design["format"]
    look = look_of(design)
    p = design["palette"]
    n = slide["total"]
    rng = seed_rng(car["id"], slide["index"])
    name = design.get("display_name") or design["creator"].title()
    if variant not in FORMATS[fmt]:
        variant = FORMATS[fmt][0]
    inner = notes_variant(variant, slide, look, name) if fmt == "notes" else chat_variant(variant, slide, look, name)
    textures = [TEXTURES[d] for d in look.get("deco", []) if d in TEXTURES][:1]
    bg = ill.background(textures, p, rng) if textures else ""
    if variant in ("notes", "typewriter"):
        bg += '<div class="layer ruled"></div>'
    if variant == "typewriter":
        bg += '<div class="layer tw-margin"></div>'
    footer_left = f'<div class="sources" data-check="text">Source: {esc(slide["sources_line"])}</div>' if slide.get("sources_line") else "<div></div>"
    if slide.get("cta_note"):
        footer_right = f'<div class="cta-note" data-check="text">{rich(slide["cta_note"])}</div>'
    elif slide["role"] == "hook":
        footer_right = f'<div class="swipe" data-check="text">Swipe {ill.icon("arrow", 34, "currentColor", 2.2)}</div>'
    else:
        footer_right = ""
    align = look.get("align", "left") if variant in ("bold", "quote-card", "notes", "typewriter") else "left"
    vpos = look.get("vpos", "center") if variant in ("bold", "notes", "typewriter", "quote-card") else "center"
    cls = f"fmt-{fmt} v-{variant} role-{slide['role']} hl-{look['highlight']} kick-{look['kicker']} falign-{align} fvpos-{vpos}"
    if p.get("light_surface"):
        cls += " surface-light"
    return f'''<div class="slide {cls}" data-index="{slide["index"]}" data-total="{n}">
  <div class="bgwrap">{bg}</div>
  <div class="frame">
    <div class="topbar">{topbar(slide, n, look)}</div>
    <div class="content" data-fit-box="1">{inner}</div>
    <div class="footer">{footer_left}{footer_right}</div>
  </div>
</div>'''
