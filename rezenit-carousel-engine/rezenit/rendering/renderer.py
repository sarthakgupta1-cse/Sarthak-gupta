"""Render carousels to 1080×1350 PNGs with Playwright/Chromium and validate every slide.

All typography is rendered by the browser from licensed font files (OFL); no image
model ever draws text. After each screenshot the page is inspected (DOM checks) and
the PNG is inspected (pixel checks)."""
from __future__ import annotations

import json
from pathlib import Path

from ..config import FONTS_DIR, chromium_executable
from ..util.log import get_logger
from . import formats, layouts, story
from .look import counter_text
from .validation import validate_png

log = get_logger("render")
CSS = (Path(__file__).parent / "templates" / "base.css").read_text() + "\n" + \
    (Path(__file__).parent / "templates" / "formats.css").read_text()

FONT_FILES = {
    "Inter": ("Inter-Variable.ttf", "100 900"), "Anton": ("Anton-Regular.ttf", "400 900"),
    "Bebas Neue": ("BebasNeue-Regular.ttf", "400 900"), "Space Grotesk": ("SpaceGrotesk-Variable.ttf", "300 700"),
    "JetBrains Mono": ("JetBrainsMono-Variable.ttf", "100 800"), "Fraunces": ("Fraunces-Variable.ttf", "100 900"),
    "DM Serif Display": ("DMSerifDisplay-Regular.ttf", "400 900"), "Bangers": ("Bangers-Regular.ttf", "400 900"),
    "Caveat": ("Caveat-Variable.ttf", "400 700"), "Archivo Black": ("ArchivoBlack-Regular.ttf", "400 900"),
    "Playfair Display": ("PlayfairDisplay-Variable.ttf", "400 900"), "Syne": ("Syne-Variable.ttf", "400 800"),
    "Oswald": ("Oswald-Variable.ttf", "200 700"), "Manrope": ("Manrope-Variable.ttf", "200 800"),
    "Bricolage Grotesque": ("BricolageGrotesque-Variable.ttf", "200 800"),
    "Instrument Serif": ("InstrumentSerif-Regular.ttf", "400 900"),
    "Big Shoulders Display": ("BigShouldersDisplay-Variable.ttf", "100 900"), "DM Sans": ("DMSans-Variable.ttf", "100 1000"),
    "Sora": ("Sora-Variable.ttf", "100 800"),
}
FONT_FACES = "\n".join(
    f'@font-face {{ font-family: "{fam}"; src: url("{(FONTS_DIR / f).as_uri()}") format("truetype"); font-weight: {w}; font-display: block; }}'
    for fam, (f, w) in FONT_FILES.items())


FIT_AND_VALIDATE_JS = r"""
async ({promoRegex, expectedCounter, families}) => {
  await document.fonts.ready;
  const box = document.querySelector('[data-fit-box]');
  const els = [...document.querySelectorAll('[data-fs]')];
  els.forEach(e => e.style.fontSize = e.dataset.fs + 'px');
  const lis = [...document.querySelectorAll('.checklist li, .cmp-item, .cmp-title, .tl-text, .tl-label, .chain-node, .bar-row, .bars, .donut-label')];
  const base = new Map(lis.map(e => [e, parseFloat(getComputedStyle(e).fontSize)]));
  let scale = 1;
  const fsAt = (e, k) => Math.max(e.dataset.fs * k, e.dataset.min ? +e.dataset.min : 0) + 'px';   // never below its minimum
  const over = () => box.scrollHeight > box.clientHeight + 1 || els.some(e => e.scrollWidth > e.clientWidth + 2);
  const shrinkText = (floor) => { while (over() && scale > floor) { scale -= 0.03;
    els.forEach(e => e.style.fontSize = fsAt(e, scale));
    lis.forEach(e => e.style.fontSize = (base.get(e) * Math.max(scale, 0.75)) + 'px'); } };
  // 1) gentle text shrink, 2) shrink diagrams/illustrations, 3) more text shrink (validator enforces minimums).
  shrinkText(0.85);
  // Diagrams shrink by real size (not CSS zoom, which breaks scrollHeight measurements):
  // list-style diagrams via their item font size, SVG diagrams via max-height.
  const visuals = [...document.querySelectorAll('.visual')];
  const vh = new Map(visuals.map(v => [v, v.getBoundingClientRect().height]));
  let vs = 1;
  // Big numbers, meme captions and speech bubbles live inside .visual: they shrink with the diagram, not the headline.
  const visualText = els.filter(e => e.closest('.visual'));
  while (over() && vs > 0.55 && (visuals.length || lis.length)) {
    vs -= 0.05;
    lis.forEach(e => e.style.fontSize = (base.get(e) * Math.min(vs, Math.max(scale, 0.75))) + 'px');
    visualText.forEach(e => e.style.fontSize = fsAt(e, Math.min(vs, scale)));
    visuals.forEach(v => { v.style.maxHeight = (vh.get(v) * vs) + 'px'; v.style.minHeight = '0px'; });
  }
  const textOnly = els.filter(e => !e.closest('.visual'));
  while (over() && scale > 0.5) {
    scale -= 0.03;
    textOnly.forEach(e => e.style.fontSize = fsAt(e, scale));
  }
  shrinkText(0.5);
  const issues = [];
  const W = 1080, H = 1350, M = 18;
  const boxR = box.getBoundingClientRect();
  if (box.scrollHeight > box.clientHeight + 2) issues.push({code: 'content_overflow', detail: `${box.scrollHeight}>${box.clientHeight}`});
  const texts = [...document.querySelectorAll('[data-check="text"]')].filter(e => e.getClientRects().length && e.innerText.trim());
  const chan = c => { const m = c.match(/[\d.]+/g); if (!m) return null; const unit = c.startsWith('color(') ? 1 : 255;
      return m.slice(0, 3).map(v => parseFloat(v) / unit); };
  const lum = c => { const m = chan(c); if (!m) return null; const [r,g,b] = m.map(v => { return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }); return 0.2126*r + 0.7152*g + 0.0722*b; };
  const alpha = c => { if (c.startsWith('color(')) { const a = c.match(/\/\s*([\d.]+)/); return a ? parseFloat(a[1]) : 1; }
      const m = c.match(/[\d.]+/g); return m && m.length > 3 ? parseFloat(m[3]) : 1; };
  // Semi-transparent text is blended over its background before measuring (e.g. 5% opacity text = invisible).
  const blendLum = (fg, bg) => { const a = alpha(fg), f = chan(fg), b = chan(bg); if (!f || !b) return null;
      const mix = f.map((v, i) => v * a + b[i] * (1 - a));
      const [r, g, bl] = mix.map(v => v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4));
      return 0.2126*r + 0.7152*g + 0.0722*bl; };
  const bgOf = el => { for (let n = el; n; n = n.parentElement) { const s = getComputedStyle(n); const bc = s.backgroundColor;
      if (bc && alpha(bc) > 0.6 && !bc.startsWith('rgba(0, 0, 0, 0)')) return bc; } return getComputedStyle(document.body).backgroundColor; };
  for (const e of texts) {
    const r = e.getBoundingClientRect();
    const label = e.innerText.trim().slice(0, 50);
    if (r.left < M || r.top < M || r.right > W - M || r.bottom > H - M) issues.push({code: 'out_of_bounds', detail: label});
    if (e.closest('[data-fit-box]') && (r.bottom > boxR.bottom + 2 || r.top < boxR.top - 2)) issues.push({code: 'clipped_by_box', detail: label});
    if (e.scrollWidth > e.clientWidth + 2) issues.push({code: 'text_clipped_horizontally', detail: label});
    const fs = parseFloat(getComputedStyle(e).fontSize);
    const min = (e.classList.contains('sources') || e.classList.contains('safety')) ? 21 : (e.dataset.min ? +e.dataset.min * 0.999 : 22);
    if (fs < min) issues.push({code: 'text_too_small', detail: `${fs.toFixed(1)}px < ${min}px: ${label}`});
    const fg = getComputedStyle(e).color; const bg = bgOf(e);
    const l1 = blendLum(fg, bg), l2 = lum(bg);
    if (l1 !== null && l2 !== null) {
      const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      const large = fs >= 40 || (fs >= 30 && parseInt(getComputedStyle(e).fontWeight) >= 700);
      if (ratio < (large ? 3 : 4.5)) issues.push({code: 'low_contrast', detail: `${ratio.toFixed(2)}: ${label}`});
    }
  }
  // Highlighted words, collage tiles and diagram text get their own contrast check.
  for (const e of document.querySelectorAll('mark, .tile.hl, svg text')) {
    if (!e.getClientRects().length || !(e.textContent || '').trim()) continue;
    const st = getComputedStyle(e);
    const fg = e instanceof SVGElement ? st.fill : st.color;
    const own = st.backgroundColor;
    const bg = (own && alpha(own) > 0.6 && !own.startsWith('rgba(0, 0, 0, 0)')) ? own : bgOf(e.parentElement || e);
    const l1 = blendLum(fg, bg), l2 = lum(bg);
    if (l1 === null || l2 === null) continue;
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    if (ratio < 3) issues.push({code: 'low_contrast', detail: `${ratio.toFixed(2)} highlight: ${e.textContent.trim().slice(0, 40)}`});
  }
  for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
    const a = texts[i], b = texts[j];
    if (a.contains(b) || b.contains(a)) continue;
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
    const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (ox > 6 && oy > 6) issues.push({code: 'overlap', detail: `${a.innerText.slice(0, 25)} ⟷ ${b.innerText.slice(0, 25)}`});
  }
  for (const img of document.images) if (!img.complete || img.naturalWidth === 0) issues.push({code: 'missing_image', detail: img.src.slice(-40)});
  // Fonts: every family the visible text actually uses must be loaded; no font file may have failed.
  for (const ff of document.fonts) if (ff.status === 'error') issues.push({code: 'font_not_loaded', detail: ff.family});
  const usedFams = new Set(texts.map(e => getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, '')));
  for (const f of usedFams) if (f) {
    if (!document.fonts.check(`40px "${f}"`)) issues.push({code: 'font_not_loaded', detail: f});
  }
  const counter = document.querySelector('.counter');
  if (expectedCounter && (!counter || counter.innerText.replace(/\s/g, '').toLowerCase() !== expectedCounter.toLowerCase())) issues.push({code: 'bad_numbering', detail: counter ? counter.innerText : 'missing'});
  const promo = new RegExp(promoRegex, 'i');
  // Subtle promotion: no download/store/link wording and no images (logo, app art) on any slide.
  if (promo.test(document.body.innerText)) issues.push({code: 'promo_wording', detail: document.body.innerText.match(promo)[0]});
  if (document.images.length) issues.push({code: 'image_present', detail: document.images[0].src.slice(-40)});
  return {scale, issues};
}
"""


def _scribble(color: str) -> str:
    c = color.replace("#", "%23")
    return ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 20' preserveAspectRatio='none'%3E"
            f"%3Cpath d='M2 14 C40 4 80 18 120 9 S180 6 198 12' fill='none' stroke='{c}' stroke-width='5' stroke-linecap='round'/%3E%3C/svg%3E\")")


def theme_css(design: dict) -> str:
    from .look import resolve_palette
    p = design["palette"] if "card_text" in design["palette"] else resolve_palette(design["palette"])
    t = design["typography"]
    light = p.get("light_surface", False)
    vars_ = {
        "--bg": p["bg"], "--bg2": p["bg2"], "--surface": p["surface"], "--text": p["text"],
        "--text-2": f"color-mix(in srgb, {p['text']} 88%, {p['bg']})", "--muted": p["muted"], "--accent": p["accent"],
        "--highlight": p["highlight"], "--on-accent": p["on_accent"], "--on-highlight": p["on_highlight"],
        "--card-bg": p["surface"], "--card-text": p["card_text"], "--card-accent": p["card_accent"],
        "--card-highlight": p["card_highlight"], "--card-muted": p["card_muted"], "--card-on-accent": p["card_on_accent"],
        "--text-on-surface": p["card_text"],
        "--display": f'"{t["display"]}"', "--body": f'"{t["body"]}"', "--mono": f'"{t["mono"]}"', "--comic": f'"{t["comic"]}"',
        "--display-case": t.get("display_case", "none"), "--display-tracking": t.get("display_tracking", "0"),
        "--meme-cap-bg": p["surface"] if light else p["text"], "--meme-cap-fg": p["card_text"] if light else p["bg"],
        "--comic-ink": "#15121A", "--panel-bg": p["surface"] if light else p["bg2"],
        "--note-bg": p["surface"] if light else p["text"], "--note-fg": p["card_text"] if light else p["bg"],
        "--tape": f"color-mix(in srgb, {p['highlight']} 70%, transparent)", "--scribble": _scribble(p["accent"]),
        "--card-scribble": _scribble(p["card_accent"]), "--brand-text": p["text"],
    }
    return ":root{" + ";".join(f"{k}:{v}" for k, v in vars_.items()) + "}"


def page_html(body: str, design: dict) -> str:
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{FONT_FACES}\n{theme_css(design)}\n{CSS}</style></head>'
            f'<body>{body}</body></html>')


class Renderer:
    def __init__(self):
        self._pw = None
        self._browser = None

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        exe = chromium_executable()
        self._browser = self._pw.chromium.launch(executable_path=exe) if exe else self._pw.chromium.launch()
        return self

    def __exit__(self, *exc):
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()

    def render_carousel(self, car: dict, design: dict, out_dir: Path) -> list[dict]:
        """Render all slides; returns [{index, path, scale, issues}]. Issues include DOM + PNG checks."""
        out_dir.mkdir(parents=True, exist_ok=True)
        html_dir = out_dir / "_html"
        html_dir.mkdir(exist_ok=True)
        slides = car["content"]["slides"]
        fams = sorted(FONT_FILES)
        results = []
        ctx = self._browser.new_context(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        page = ctx.new_page()
        try:
            for s in slides:
                if design.get("format") == "story":
                    doc = story.page_html(s, design)
                elif design.get("format") in formats.FORMATS:
                    doc = page_html(formats.format_slide(s, car, design, car["design_style"]), design)
                else:
                    doc = page_html(layouts.value_slide(s, car, design, car["design_style"]), design)
                hp = html_dir / f"slide-{s['index']:02d}.html"
                hp.write_text(doc, encoding="utf-8")
                page.goto(hp.as_uri(), wait_until="load")
                from ..content.quality import PROMO_RE
                res = page.evaluate(FIT_AND_VALIDATE_JS, {
                    "promoRegex": PROMO_RE.pattern,
                    "expectedCounter": "" if design.get("format") == "story" else
                    counter_text(layouts.look_of(design), s["index"], s["total"]).replace(" ", ""),
                    "families": fams})
                png = out_dir / f"slide-{s['index']:02d}.png"
                page.screenshot(path=str(png), clip={"x": 0, "y": 0, "width": 1080, "height": 1350})
                issues = res["issues"] + validate_png(png, design)
                results.append({"index": s["index"], "path": str(png), "scale": res["scale"], "issues": issues})
            if design.get("format") == "story" and design.get("cta") and slides:
                # The app CTA slide: the one place download/store wording is allowed (so no promo check here).
                n = len(slides) + 1
                hp = html_dir / f"slide-{n:02d}.html"
                hp.write_text(story.cta_page_html(design, n, n), encoding="utf-8")
                page.goto(hp.as_uri(), wait_until="load")
                res = page.evaluate(FIT_AND_VALIDATE_JS, {"promoRegex": "(?!)", "expectedCounter": "", "families": fams})
                png = out_dir / f"slide-{n:02d}.png"
                page.screenshot(path=str(png), clip={"x": 0, "y": 0, "width": 1080, "height": 1350})
                issues = res["issues"] + validate_png(png, {**design, "skip_edge_check": True})
                results.append({"index": n, "path": str(png), "scale": res["scale"], "issues": issues, "cta": design["cta"]["variant"]})
        finally:
            ctx.close()
        (out_dir / "_html" / "render_report.json").write_text(json.dumps(results, indent=1))
        return results
