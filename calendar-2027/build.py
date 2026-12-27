"""Build the 2027 wall planner (48 x 36 in) as an SVG with all text outlined.

Usage: build.py <font-dir> <out.svg>
font-dir holds the unpacked @fontsource/bodoni-moda and @fontsource/jost packages.
Needs: fonttools, brotli, uharfbuzz. Units are points (72 per inch).
"""
import calendar, io, math, sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

FONTS, OUT = sys.argv[1:3]
YEAR, IN = 2027, 72
W, H = 48 * IN, 36 * IN
INK = "#1d2230"


class Face:
    def __init__(self, pkg, weight):
        f = TTFont(f"{FONTS}/fontsource-{pkg}/package/files/{pkg}-latin-{weight}-normal.woff2")
        f.flavor = None
        b = io.BytesIO(); f.save(b)
        self.glyphs, self.order = f.getGlyphSet(), f.getGlyphOrder()
        self.upm = f["head"].unitsPerEm
        self.hb = hb.Font(hb.Face(b.getvalue()))

    def text(self, s, x, y, size, fill, anchor="start", track=0):
        """Outlined text with baseline at y; track is in em."""
        buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False, "lnum": True})
        k = size / self.upm
        adv = [p.x_advance * k + track * size for p in buf.glyph_positions]
        width = sum(adv) - track * size
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for g, a, p in zip(buf.glyph_infos, adv, buf.glyph_positions):
            t = TransformPen(pen, (k, 0, 0, -k, x + p.x_offset * k, y))
            self.glyphs[self.order[g.codepoint]].draw(t)
            x += a
        out.append(f'<path fill="{fill}" d="{pen.getCommands()}"/>')
        return width


def oklch(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l, m, s = ((L + .3963377774*a + .2158037573*b) ** 3,
               (L - .1055613458*a - .0638541728*b) ** 3,
               (L - .0894841775*a - 1.291485548*b) ** 3)
    rgb = (4.0767416621*l - 3.3077115913*m + .2309699292*s,
           -1.2684380046*l + 2.6097574011*m - .3413193965*s,
           -.0041960863*l - .7034186147*m + 1.707614701*s)
    enc = lambda v: 12.92*v if v <= .0031308 else 1.055 * v ** (1/2.4) - .055
    return "#" + "".join(f"{round(255 * enc(min(1, max(0, v)))):02x}" for v in rgb)


# One hue per month, travelling once round the wheel: winter blue, spring green,
# summer gold and coral, autumn plum, back to indigo.
HUES = [250, 218, 178, 145, 112, 82, 58, 34, 8, -20, -48, -78]
LIGHT = [.47, .50, .50, .53, .58, .64, .62, .58, .52, .46, .43, .41]


out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="48in" height="36in" viewBox="0 0 {W} {H}">',
       f'<title>{YEAR} wall planner</title><rect width="{W}" height="{H}" fill="#fff"/>']
rect = lambda x, y, w, h, extra: out.append(
    f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" {extra}/>')
display, displaym, sans, sansm = Face("bodoni-moda", 400), Face("bodoni-moda", 500), Face("jost", 400), Face("jost", 500)

M = 1.75 * IN                       # clear margin for hems and eyelets
LABEL = 2.9 * IN
GX, GY = M + LABEL, 7.35 * IN
CW, RH = (W - M - GX) / 31, (H - M - GY) / 12
bottom = H - M

# Header: year on the left, name and quote on the right
base = 5.85 * IN
display.text(str(YEAR), M - 8, base, 5.55 * IN, INK, track=-.015)
right = W - M
displaym.text("The Year of Sarthak", right, 3.3 * IN, 170, INK, "end")
sans.text("\u201cArise, awake, and stop not till the goal is reached.\u201d", right, 4.8 * IN, 68, INK, "end")
sans.text("Swami Vivekananda", right, base, 40, "#5b6070", "end", .02)

# Months: a closed 12 x 31 grid, days 1 to 31 straight across
for m in range(1, 13):
    y = GY + (m - 1) * RH
    L, h = LIGHT[m-1], HUES[m-1]
    tint, num = oklch(.915, .045, h), oklch(min(L, .45), .10, h)
    rect(M, y, LABEL, RH, f'fill="{oklch(L, .11, h)}"')
    displaym.text(calendar.month_abbr[m].upper(), M + LABEL / 2, y + RH / 2 + 23, 64, "#fff", "middle", .04)
    for d in range(1, calendar.monthrange(YEAR, m)[1] + 1):
        x, wk = GX + (d - 1) * CW, calendar.weekday(YEAR, m, d)
        if wk > 4:
            rect(x, y, CW, RH, f'fill="{tint}"')
        face, col = (sansm, num) if wk > 4 else (sans, INK)
        face.text(str(d), x + .12 * IN, y + .5 * IN, 37, col)
        face.text(calendar.day_abbr[wk][0], x + CW - .12 * IN, y + .5 * IN, 26, col if wk > 4 else "#5b6070", "end")

grid = "".join(f"M{M:.2f} {GY + r*RH:.2f}H{W - M:.2f}" for r in range(1, 12))
grid += "".join(f"M{GX + c*CW:.2f} {GY:.2f}V{bottom:.2f}" for c in range(31))
out.append(f'<path d="{grid}" stroke="{INK}" stroke-width="2.5"/>')
rect(M, GY, W - 2 * M, bottom - GY, f'fill="none" stroke="{INK}" stroke-width="5"')

out.append("</svg>")
open(OUT, "w").write("\n".join(out))
