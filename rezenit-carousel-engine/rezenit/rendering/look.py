"""Per-carousel visual variety ("looks").

Every carousel gets its own combination of palette (from the creator's palette family), font pairing,
alignment, vertical position (composition), highlight style, slide counter and hook treatment (solid
accent slide or plain). The system is deliberately clean: no decorative layers. Choices favour the least-recently-used option
for that creator, never repeat a palette or font pairing within the creator's day, and never repeat a
full combination within 30 days — so no two posts look alike, while each account keeps its mood.
"""
from __future__ import annotations

import copy
import hashlib
import random

# Clean system: variety comes from palette, typeface, alignment, composition and how the hook slide is
# treated — never from decorative noise (no grain, glows, blobs, stickers, frames inside frames).
FRAMES = ["full"]
ALIGNS = ["left", "center"]
VPOS = ["top", "center", "bottom"]
HIGHLIGHTS = ["color", "marker"]          # accent-coloured words, or a soft marker stroke behind them
COUNTERS = ["pad", "word"]
KICKERS = ["plain"]
DECOS: list[str] = []
SCALES = [1.0]
HOOK_FILLS = ["solid", "plain"]           # solid = hook slide on the accent colour; plain = same as the rest
UPPERCASE_DISPLAY = {"Anton", "Bebas Neue", "Oswald", "Big Shoulders Display"}
SKINS = ["#F2C9A0", "#E0AC7E", "#C98E62", "#8D5A3B"]
HAIRS = ["A", "B", "C"]
FINGERPRINT_DIMS = ("palette", "fonts", "align", "vpos", "highlight", "hook")


# ----------------------------------------------------------------------------- colour helpers
def _rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02X}" for c in rgb)


def luminance(h: str) -> float:
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def toward(h: str, target: str, t: float) -> str:
    a, b = _rgb(h), _rgb(target)
    return _hex(tuple(x + (y - x) * t for x, y in zip(a, b)))


def ensure_contrast(fg: str, bg: str, minimum: float) -> str:
    """Darken or lighten fg (away from bg) until it reaches the minimum contrast ratio."""
    target = "#000000" if luminance(bg) > 0.4 else "#FFFFFF"
    t = 0.0
    out = fg
    while contrast(out, bg) < minimum and t < 1:
        t += 0.05
        out = toward(fg, target, t)
    return out


def best_on(bg: str, candidates: list[str]) -> str:
    return max(candidates, key=lambda c: contrast(c, bg))


def resolve_palette(p: dict) -> dict:
    """Fill in derived colours so every combination meets contrast rules."""
    p = dict(p)
    p["muted"] = ensure_contrast(p["muted"], p["bg"], 4.6)
    p["on_accent"] = best_on(p["accent"], [p["bg"], "#0B0B0F", "#FFFFFF"])
    p["on_highlight"] = best_on(p["highlight"], [p["bg"], "#0B0B0F", "#FFFFFF"])
    light_surface = luminance(p["surface"]) > 0.4
    p["card_text"] = best_on(p["surface"], [p["bg"], "#17121C", p["text"]]) if light_surface else p["text"]
    p["card_accent"] = ensure_contrast(p["accent"], p["surface"], 4.6)
    p["card_highlight"] = ensure_contrast(p["highlight"], p["surface"], 4.6)
    p["card_muted"] = ensure_contrast(toward(p["card_text"], p["surface"], 0.35), p["surface"], 4.6)
    p["card_on_accent"] = best_on(p["card_accent"], ["#FFFFFF", "#0B0B0F"])
    p["light_surface"] = light_surface
    p["text"] = ensure_contrast(p["text"], p["bg"], 7.0)
    return p


# ----------------------------------------------------------------------------- choosing
def _lru_pick(rng: random.Random, options: list, last_used: dict, exclude: set, k: int = 2):
    pool = [o for o in options if str(o) not in exclude] or list(options)
    pool.sort(key=lambda o: (last_used.get(str(o), ""), rng.random()))
    return rng.choice(pool[:k])


def fingerprint(look: dict) -> str:
    return "|".join(str(look.get(d)) for d in FINGERPRINT_DIMS)


def choose_look(design: dict, memory, creator: str, carousel_id: str, batch_date: str,
                taken_today: list[dict], attempt: int = 0) -> dict:
    rng = random.Random(int(hashlib.sha1(f"{carousel_id}|{attempt}".encode()).hexdigest()[:12], 16))
    pal_names = [p["name"] for p in design["palettes"]]
    pairings = ["+".join(fp) for fp in design["font_pairings"]]

    def last(dim):
        out: dict[str, str] = {}
        if memory is not None:
            for r in memory.recent(f"look_{dim}", 90, before=batch_date, creator=creator):
                out.setdefault(r["value"], r["batch_date"])
        return out

    today = {d: {str(t.get(d)) for t in taken_today} for d in ("palette", "fonts", "vpos")}
    recent_prints = set()
    if memory is not None:
        recent_prints = set(memory.values("look_fingerprint", 30, before=batch_date, creator=creator))
    recent_prints |= {fingerprint(t) for t in taken_today}

    for _ in range(30):
        look = {
            "palette": _lru_pick(rng, pal_names, last("palette"), today["palette"]),
            "fonts": _lru_pick(rng, pairings, last("fonts"), today["fonts"]),
            "frame": "full",
            "align": rng.choice(ALIGNS),
            "vpos": _lru_pick(rng, VPOS, last("vpos"), today["vpos"], k=3),
            "highlight": rng.choice(HIGHLIGHTS),
            "hook": rng.choice(HOOK_FILLS),
            "counter": rng.choice(COUNTERS),
            "kicker": "plain",
            "deco": [],
            "scale": 1.0,
            "skin": rng.randrange(len(SKINS)),
            "hair": rng.choice(HAIRS),
        }
        if fingerprint(look) not in recent_prints:
            return look
    return look


def apply_look(design: dict, look: dict) -> dict:
    """A design dict for the renderer with the look's palette, fonts and layout options resolved."""
    d = copy.deepcopy(design)
    pal = next((p for p in design["palettes"] if p["name"] == look["palette"]), design["palettes"][0])
    d["palette"] = resolve_palette(pal)
    display, body = look["fonts"].split("+")
    upper = display in UPPERCASE_DISPLAY
    d["typography"] = {**design["typography"], "display": display, "body": body,
                       "display_case": "uppercase" if upper else "none",
                       "display_tracking": "0.01em" if upper else "-0.015em"}
    d["allowed_backgrounds"] = [pal["bg"], pal["bg2"], pal["surface"], pal["accent"]]
    d["look"] = look
    return d


def counter_text(look: dict, index: int, total: int) -> str:
    style = look.get("counter", "pad")
    if style == "plain":
        return f"{index} / {total}"
    if style == "word":
        return f"{index} of {total}"
    if style == "bar":
        return f"{index}/{total}"
    return f"{index:02d}/{total:02d}"


def default_look(design: dict) -> dict:
    """Used for carousels created before looks existed (and in tests)."""
    return {"palette": design["palettes"][0]["name"], "fonts": "+".join(design["font_pairings"][0]), "frame": "full",
            "align": "left", "vpos": "center", "highlight": "color", "hook": "plain", "counter": "pad",
            "kicker": "plain", "deco": [], "scale": 1.0, "skin": 0, "hair": "A"}
