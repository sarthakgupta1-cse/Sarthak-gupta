"""Original, programmatic SVG illustrations: icons, characters, diagrams, backgrounds.
Everything here is drawn from primitives — no external artwork."""
from __future__ import annotations

import html
import math
import random

# ----------------------------------------------------------------------------- icons (24×24 stroke paths)
ICONS = {
    "phone": '<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M10.5 18.5h3"/>',
    "lock": '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/><circle cx="12" cy="15.5" r="1.3"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.2l3.2 2"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.8 6.8 0 0 0 10.5 10.5z"/>',
    "heart": '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/>',
    "users": '<circle cx="9" cy="8.5" r="3.2"/><path d="M3 20c.6-3.6 3-5.5 6-5.5s5.4 1.9 6 5.5"/><circle cx="17" cy="9.5" r="2.6"/><path d="M16.5 14.6c2.4.2 4 1.9 4.5 5.4"/>',
    "chat": '<path d="M4 5.5h16v10H10l-4.5 4v-4H4z"/><path d="M8 10.5h8"/>',
    "flame": '<path d="M12 21c-3.9 0-6.5-2.6-6.5-6.2 0-3.4 2.6-5.3 3.6-8.8 1.5 1.6 2.2 3 2.3 4.7 1.2-.8 2-2.2 2.2-3.8 2.4 2.1 2.9 5 2.9 7.9 0 3.6-2.6 6.2-4.5 6.2z"/>',
    "shield": '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="M8.8 12l2.3 2.3 4.2-4.6"/>',
    "pen": '<path d="M4 20l1-4.2L15.8 5a2 2 0 0 1 2.9 0l.3.3a2 2 0 0 1 0 2.9L8.2 19z"/><path d="M13.5 7.3l3.2 3.2"/>',
    "wave": '<path d="M2 14c2.5 0 2.5-5 5-5s2.5 7 5 7 2.5-9 5-9 2.5 7 5 7"/>',
    "brain": '<path d="M9 4.5a3 3 0 0 0-3 3 3 3 0 0 0-2 5.2A3.2 3.2 0 0 0 7.5 18 2.8 2.8 0 0 0 12 19V5.6A2.6 2.6 0 0 0 9 4.5z"/><path d="M15 4.5a3 3 0 0 1 3 3 3 3 0 0 1 2 5.2A3.2 3.2 0 0 1 16.5 18 2.8 2.8 0 0 1 12 19"/><path d="M8 10.5c1.2 0 2 .8 2 2M16 10.5c-1.2 0-2 .8-2 2"/>',
    "spark": '<path d="M12 2.5l1.9 6.1 6.1 1.9-6.1 1.9L12 18.5l-1.9-6.1L4 10.5l6.1-1.9z"/><path d="M19 17l.7 2.3L22 20l-2.3.7L19 23l-.7-2.3L16 20l2.3-.7z"/>',
    "eye": '<path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "door": '<path d="M6 21V4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21"/><path d="M3.5 21h17"/><circle cx="14.5" cy="12.5" r="1"/>',
    "leaf": '<path d="M5 19c0-8 5.5-13.5 15-14-0.5 9.5-6 15-14 15"/><path d="M5 19l7.5-7.5"/>',
    "check": '<path d="M4.5 12.5l4.5 4.5 10-10"/>',
    "arrow": '<path d="M4 12h15M13.5 6.5L19 12l-5.5 5.5"/>',
    "arrow_down": '<path d="M12 4v15M6.5 13.5L12 19l5.5-5.5"/>',
}


def icon(name: str, size: int = 96, color: str = "currentColor", stroke: float = 1.6) -> str:
    body = ICONS.get(name, ICONS["spark"])
    return (f'<svg class="icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


# ----------------------------------------------------------------------------- characters
EXPRESSIONS = {
    #             brows (left, right path), eyes, mouth
    "neutral":    ("M-26 -18 l18 0", "M8 -18 l18 0", "dot", "M-14 22 q14 4 28 0"),
    "tired":      ("M-26 -16 l18 3", "M8 -13 l18 -3", "half", "M-12 24 l24 0"),
    "shocked":    ("M-26 -26 q9 -8 18 0", "M8 -26 q9 -8 18 0", "wide", "O"),
    "smug":       ("M-26 -18 l18 0", "M8 -24 q9 -6 18 2", "dot", "M-12 20 q16 10 26 -4"),
    "calm":       ("M-26 -20 q9 -4 18 0", "M8 -20 q9 -4 18 0", "closed", "M-14 18 q14 12 28 0"),
    "sad":        ("M-26 -14 l18 -6", "M8 -20 l18 6", "dot", "M-14 28 q14 -12 28 0"),
    "determined": ("M-26 -22 l18 6", "M8 -16 l18 -6", "dot", "M-14 22 l28 0"),
}


SKINS = ["#F2C9A0", "#E0AC7E", "#C98E62", "#8D5A3B"]


def character(expression: str = "neutral", variant: str = "A", palette: dict | None = None, prop: str = "none",
              scale: float = 1.0, look: dict | None = None) -> str:
    p = palette or {}
    base = (look or {}).get("skin", 0)
    skin = SKINS[(base + (0 if variant == "A" else 2)) % len(SKINS)]
    shirt = p.get("accent", "#FF6B2C") if variant == "A" else p.get("highlight", "#7FE7FF")
    hair = "#2B2321" if variant == "A" else "#1B1412"
    hair_style = (look or {}).get("hair", "A") if variant == "A" else ("B" if (look or {}).get("hair") != "B" else "C")
    line = "#15121A"
    brow_l, brow_r, eyes, mouth = EXPRESSIONS.get(expression, EXPRESSIONS["neutral"])
    if eyes == "dot":
        eye_svg = '<circle cx="-17" cy="-4" r="5"/><circle cx="17" cy="-4" r="5"/>'
    elif eyes == "half":
        eye_svg = ('<path d="M-24 -4 q7 6 14 0" fill="none" stroke-width="5"/><path d="M10 -4 q7 6 14 0" fill="none" stroke-width="5"/>'
                   '<path d="M-24 6 q7 3 14 0M10 6 q7 3 14 0" fill="none" stroke-width="2.5" opacity=".5"/>')
    elif eyes == "wide":
        eye_svg = ('<circle cx="-17" cy="-4" r="10" fill="#fff" stroke-width="3"/><circle cx="17" cy="-4" r="10" fill="#fff" stroke-width="3"/>'
                   '<circle cx="-17" cy="-4" r="4"/><circle cx="17" cy="-4" r="4"/>')
    else:  # closed
        eye_svg = '<path d="M-24 -4 q7 -6 14 0M10 -4 q7 -6 14 0" fill="none" stroke-width="5"/>'
    mouth_svg = ('<ellipse cx="0" cy="26" rx="9" ry="12" fill="#3A1E1E"/>' if mouth == "O"
                 else f'<path d="{mouth}" fill="none" stroke-width="5" stroke-linecap="round"/>')
    hair_svg = {
        "A": '<path d="M-62 -20 q2 -58 62 -58 q60 0 62 58 q-20 -26 -62 -28 q-40 2 -62 28z"/>',
        "B": '<path d="M-64 -6 q-6 -70 64 -72 q70 2 64 72 q-6 -40 -30 -44 q-10 16 -34 14 q-30 -2 -64 30z"/>',
        "C": '<circle cx="0" cy="-74" r="26"/><path d="M-60 -18 q0 -52 60 -54 q60 2 60 54 q-26 -30 -60 -30 q-34 0 -60 30z"/>',
    }[hair_style]
    prop_svg = ""
    if prop == "phone":
        prop_svg = ('<g transform="translate(58 150) rotate(-12)"><rect x="-22" y="-40" width="44" height="80" rx="8" fill="#0E0D12" '
                    f'stroke="{line}" stroke-width="4"/><rect x="-16" y="-32" width="32" height="62" rx="3" fill="{p.get("highlight", "#9DE")}" opacity=".9"/></g>'
                    f'<path d="M40 110 q30 10 22 40" fill="none" stroke="{skin}" stroke-width="22" stroke-linecap="round"/>')
    return f'''<svg class="character" viewBox="-130 -110 260 330" width="{int(260 * scale)}" height="{int(330 * scale)}">
  <g stroke="{line}" stroke-width="4" stroke-linejoin="round">
    <path d="M-92 220 q0 -110 92 -112 q92 2 92 112z" fill="{shirt}"/>
    <rect x="-18" y="58" width="36" height="34" rx="10" fill="{skin}"/>
    <circle cx="0" cy="0" r="66" fill="{skin}"/>
    <g fill="{hair}" stroke="none">{hair_svg}</g>
    <g fill="none" stroke-width="5" stroke-linecap="round"><path d="{brow_l}"/><path d="{brow_r}"/></g>
    <g fill="{line}" stroke="{line}">{eye_svg}</g>
    <g stroke="{line}">{mouth_svg}</g>
    {prop_svg}
  </g>
</svg>'''


def scene(name: str, palette: dict) -> str:
    """Simple backdrop shapes behind a character."""
    a, s = palette.get("accent", "#f80"), palette.get("surface", "#222")
    if name == "bed":
        return (f'<svg class="scene" viewBox="0 0 600 260" preserveAspectRatio="none"><rect x="0" y="120" width="600" height="140" rx="30" fill="{s}"/>'
                f'<rect x="20" y="60" width="160" height="90" rx="30" fill="{palette.get("muted", "#888")}" opacity=".5"/>'
                f'<path d="M180 150 q200 -60 420 0 v110 H180z" fill="{a}" opacity=".55"/></svg>')
    if name == "mirror":
        return (f'<svg class="scene" viewBox="0 0 600 260"><ellipse cx="300" cy="120" rx="150" ry="120" fill="none" stroke="{a}" stroke-width="10"/>'
                f'<path d="M230 60 l40 -20M250 90 l50 -26" stroke="{palette.get("text", "#fff")}" stroke-width="6" opacity=".4"/></svg>')
    if name == "desk":
        return (f'<svg class="scene" viewBox="0 0 600 260"><rect x="40" y="150" width="520" height="22" rx="8" fill="{s}"/>'
                f'<rect x="200" y="60" width="200" height="90" rx="10" fill="{palette.get("bg2", "#333")}" stroke="{a}" stroke-width="6"/></svg>')
    return ""


# ----------------------------------------------------------------------------- diagrams
def habit_loop(cue: str, routine: str, reward: str, p: dict) -> str:
    def node(x, y, label, title, color):
        return (f'<g><circle cx="{x}" cy="{y}" r="118" style="fill:var(--bg);stroke:{color}" stroke-width="6"/>'
                f'<foreignObject x="{x - 100}" y="{y - 78}" width="200" height="160"><div class="node-text">'
                f'<b style="color:{color}">{title}</b><span>{html.escape(label)}</span></div></foreignObject></g>')
    return f'''<svg class="diagram habit-loop" viewBox="0 0 860 640">
  <defs><marker id="ah" markerWidth="12" markerHeight="12" refX="6" refY="6" orient="auto"><path d="M0 0L12 6L0 12z" style="fill:var(--muted)"/></marker></defs>
  <path d="M520 150 Q690 200 690 360" fill="none" style="stroke:var(--muted)" stroke-width="5" marker-end="url(#ah)"/>
  <path d="M560 520 Q430 610 300 520" fill="none" style="stroke:var(--muted)" stroke-width="5" marker-end="url(#ah)"/>
  <path d="M170 360 Q170 200 340 150" fill="none" style="stroke:var(--muted)" stroke-width="5" marker-end="url(#ah)"/>
  {node(430, 130, cue, "CUE", "var(--accent)")}
  {node(690, 470, routine, "ROUTINE", "var(--highlight)")}
  {node(170, 470, reward, "REWARD", "var(--text)")}
</svg>'''


def wave(start: str, peak: str, end: str, p: dict) -> str:
    return f'''<svg class="diagram wave" viewBox="0 0 900 420">
  <defs><linearGradient id="wg" x1="0" x2="1"><stop offset="0" style="stop-color:var(--highlight)"/><stop offset=".5" style="stop-color:var(--accent)"/><stop offset="1" style="stop-color:var(--highlight)"/></linearGradient></defs>
  <path d="M20 340 C220 340 300 60 450 60 C600 60 680 340 880 340" fill="none" stroke="url(#wg)" stroke-width="12" stroke-linecap="round"/>
  <path d="M20 370 H880" style="stroke:var(--muted)" stroke-width="2" stroke-dasharray="6 10"/>
  <circle cx="450" cy="60" r="14" style="fill:var(--accent)"/>
  <text x="40" y="410" class="dlabel" style="fill:var(--text)">{html.escape(start)}</text>
  <text x="450" y="36" class="dlabel" text-anchor="middle" style="fill:var(--text)" dy="-6">{html.escape(peak)}</text>
  <text x="860" y="410" class="dlabel" text-anchor="end" style="fill:var(--text)">{html.escape(end)}</text>
</svg>'''


def donut(percent: float, p: dict) -> str:
    pct = max(0.0, min(100.0, float(percent)))
    r, c = 150, 2 * math.pi * 150
    dash = c * pct / 100
    return f'''<svg class="diagram donut" viewBox="0 0 400 400">
  <circle cx="200" cy="200" r="{r}" fill="none" style="stroke:color-mix(in srgb, var(--text) 14%, transparent)" stroke-width="44"/>
  <circle cx="200" cy="200" r="{r}" fill="none" style="stroke:var(--accent)" stroke-width="44" stroke-dasharray="{dash:.1f} {c:.1f}"
          transform="rotate(-90 200 200)" stroke-linecap="round"/>
  <text x="200" y="228" text-anchor="middle" class="donut-value" style="fill:var(--text)">{pct:g}%</text>
</svg>'''


def bar_chart(bars: list[dict], unit: str, p: dict) -> str:
    bars = [b for b in bars if isinstance(b, dict)][:5]
    if not bars:
        return ""
    vmax = max(float(b.get("value", 0) or 0) for b in bars) or 1
    rows = []
    colors = [p["accent"], p["highlight"], *p["support"]]
    for i, b in enumerate(bars):
        v = float(b.get("value", 0) or 0)
        w = max(4, 100 * v / vmax)
        rows.append(f'<div class="bar-row"><div class="bar-label">{html.escape(str(b.get("label", "")))}</div>'
                    f'<div class="bar-track"><div class="bar-fill" style="width:{w:.1f}%;background:{colors[i % len(colors)]}"></div>'
                    f'<span class="bar-value">{v:g}{html.escape(unit or "")}</span></div></div>')
    return f'<div class="diagram bars">{"".join(rows)}</div>'


# ----------------------------------------------------------------------------- backgrounds
def grain(opacity: float = 0.14, seed: int = 3) -> str:
    return (f'<svg class="layer grain" width="1080" height="1350"><filter id="n{seed}"><feTurbulence type="fractalNoise" '
            f'baseFrequency="0.85" numOctaves="3" seed="{seed}" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/></filter>'
            f'<rect width="100%" height="100%" filter="url(#n{seed})" opacity="{opacity}"/></svg>')


def background(treatments: list[str], p: dict, rng: random.Random) -> str:
    layers = []
    for t in treatments:
        if t == "ember-glow":
            x, y = rng.randint(10, 90), rng.randint(55, 95)
            layers.append(f'<div class="layer" style="background:radial-gradient(circle at {x}% {y}%, {p["accent"]}55 0%, '
                          f'{p["support"][0]}33 28%, transparent 60%)"></div>')
        elif t == "vignette":
            layers.append('<div class="layer" style="background:radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(0,0,0,.65) 100%)"></div>')
        elif t == "light-streak":
            ang = rng.randint(-30, 30)
            layers.append(f'<div class="layer streak" style="transform:rotate({ang}deg);background:linear-gradient(90deg, transparent 30%, '
                          f'{p["highlight"]}18 48%, {p["accent"]}22 52%, transparent 70%)"></div>')
        elif t == "film-grain":
            layers.append(grain(0.16, rng.randint(1, 99)))
        elif t == "letterbox":
            layers.append('<div class="layer letterbox"></div>')
        elif t == "graph-grid":
            layers.append(f'<div class="layer" style="background-image:linear-gradient({p["accent"]}14 2px, transparent 2px),'
                          f'linear-gradient(90deg, {p["accent"]}14 2px, transparent 2px);background-size:54px 54px"></div>')
        elif t == "dot-matrix":
            layers.append(f'<div class="layer" style="background-image:radial-gradient({p["highlight"]}30 2.5px, transparent 3px);'
                          f'background-size:36px 36px;-webkit-mask-image:linear-gradient(160deg,#000,transparent 70%)"></div>')
        elif t == "signal-lines":
            pts = " ".join(f"{x},{1240 + rng.randint(-50, 50)}" for x in range(0, 1100, 60))
            layers.append(f'<svg class="layer" width="1080" height="1350"><polyline points="{pts}" fill="none" stroke="{p["accent"]}" '
                          f'stroke-width="3" opacity=".45"/></svg>')
        elif t == "scan-glow":
            layers.append(f'<div class="layer" style="background:radial-gradient(ellipse at 50% -10%, {p["highlight"]}33, transparent 60%)"></div>')
        elif t == "soft-blobs":
            blobs = "".join(f'<circle cx="{rng.randint(0, 1080)}" cy="{rng.randint(0, 1350)}" r="{rng.randint(160, 300)}" '
                            f'fill="{c}" opacity=".35"/>' for c in (p["highlight"], p["accent"], p["support"][1]))
            layers.append(f'<svg class="layer" width="1080" height="1350" style="filter:blur(70px)">{blobs}</svg>')
        elif t == "dusk-gradient":
            layers.append(f'<div class="layer" style="background:linear-gradient(170deg, {p["bg"]} 0%, {p["bg2"]} 70%, {p["support"][1]} 100%)"></div>')
        elif t == "halftone":
            layers.append(f'<div class="layer" style="background-image:radial-gradient({p["text"]}22 3px, transparent 3.5px);'
                          f'background-size:22px 22px;-webkit-mask-image:radial-gradient(circle at 80% 20%, #000, transparent 55%)"></div>')
    return "".join(layers)


def esc(text: str) -> str:
    return html.escape(text or "")
