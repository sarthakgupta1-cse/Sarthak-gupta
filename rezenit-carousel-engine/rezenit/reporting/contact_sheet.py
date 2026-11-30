"""Contact sheets: one JPEG per creator showing every slide of every carousel, for the email."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import FONTS_DIR

THUMB_W, THUMB_H = 216, 270
PAD, LABEL_H = 14, 54


def _font(size: int, bold: bool = False):
    try:
        f = ImageFont.truetype(str(FONTS_DIR / "Inter-Variable.ttf"), size)
        if bold:
            try:
                f.set_variation_by_name("Bold")
            except Exception:  # noqa: BLE001
                pass
        return f
    except OSError:
        return ImageFont.load_default()


def build(rows: list[dict], out: Path, title: str, bg: str = "#111111", fg: str = "#F2F2F2", accent: str = "#FF6B2C",
          thumb_w: int = THUMB_W) -> Path:
    """rows: [{label, slides: [png paths]}]. Writes a JPEG and returns its path."""
    thumb_h = int(thumb_w * 1.25)
    cols = max((len(r["slides"]) for r in rows), default=1)
    width = PAD + cols * (thumb_w + PAD)
    height = 90 + len(rows) * (LABEL_H + thumb_h + PAD) + PAD
    sheet = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(sheet)
    d.text((PAD, 24), title, fill=fg, font=_font(34, True))
    y = 90
    for r in rows:
        d.rectangle([PAD, y + 12, PAD + 8, y + 40], fill=accent)
        d.text((PAD + 20, y + 10), r["label"][:110], fill=fg, font=_font(22, True))
        y += LABEL_H
        for i, p in enumerate(r["slides"]):
            try:
                with Image.open(p) as im:
                    th = im.convert("RGB").resize((thumb_w, thumb_h), Image.LANCZOS)
                sheet.paste(th, (PAD + i * (thumb_w + PAD), y))
            except OSError:
                d.rectangle([PAD + i * (thumb_w + PAD), y, PAD + i * (thumb_w + PAD) + thumb_w, y + thumb_h], outline="#f33", width=3)
        y += thumb_h + PAD
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, "JPEG", quality=82, optimize=True)
    return out
