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
def season(m):
    """(lightness, hue) at fractional month m, interpolated."""
    i = max(0, min(10, int(m))); f = min(1, max(0, m - i))
    return LIGHT[i] + (LIGHT[i+1]-LIGHT[i])*f, HUES[i] + (HUES[i+1]-HUES[i])*f


out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="48in" height="36in" viewBox="0 0 {W} {H}">',
       f'<title>{YEAR} wall planner</title><rect width="{W}" height="{H}" fill="#fff"/>']
rect = lambda x, y, w, h, extra: out.append(
    f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" {extra}/>')
display, displaym, sans, sansm = Face("bodoni-moda", 400), Face("bodoni-moda", 500), Face("jost", 400), Face("jost", 500)

M = 1.75 * IN                       # clear margin for hems and eyelets
LABEL = 4.35 * IN
GX = M + LABEL
CW = (W - M - GX) / 37
GY, RH, GAP = 7.45 * IN, 2.08 * IN, .11 * IN
STEP = RH + GAP
bottom = GY + 12 * STEP - GAP

# Header: the year, and one line per day rising and falling with the seasons
base = 5.75 * IN
yw = display.text(str(YEAR), M - 8, base, 5.55 * IN, INK, track=-.015)
days = 366 if calendar.isleap(YEAR) else 365
x0, x1 = M + yw + 1.5 * IN, W - M
n = 0
for m in range(1, 13):
    dim = calendar.monthrange(YEAR, m)[1]
    for d in range(1, dim + 1):
        L, h = season(m - 1 + (d - .5) / dim - .5)
        x = x0 + (x1 - x0) * n / (days - 1)
        ht = (.75 + 3.1 * (.5 - .5 * math.cos(2 * math.pi * (n + 10) / days))) * IN
        out.append(f'<path d="M{x:.2f} {base:.2f}V{base-ht:.2f}" stroke="{oklch(L, .115, h)}" stroke-width="2.6"/>')
        n += 1

# Weekday heads, above and below
for y in (GY - .27 * IN, bottom + .56 * IN):
    for c in range(37):
        wk = c % 7
        (sansm if wk > 4 else sans).text("Mon Tue Wed Thu Fri Sat Sun".split()[wk], GX + (c + .5) * CW, y, 25,
                  INK if wk > 4 else "#5b6070", "middle", .02)

for m in range(1, 13):
    y = GY + (m - 1) * STEP
    L, h = LIGHT[m-1], HUES[m-1]
    solid, line = oklch(L, .11, h), oklch(.73, .05, h)
    sat, sun, num = oklch(.955, .022, h), oklch(.905, .048, h), oklch(min(L, .47), .10, h)
    rect(M, y, LABEL - .11 * IN, RH, f'fill="{solid}"')
    displaym.text(calendar.month_name[m], M + .32 * IN, y + RH - .42 * IN, 49, "#fff", track=.005)
    first, dim = calendar.monthrange(YEAR, m)
    for d in range(1, dim + 1):
        c = first + d - 1
        x, wk = GX + c * CW, c % 7
        if wk > 4:
            rect(x, y, CW, RH, f'fill="{sun if wk == 6 else sat}"')
        (sansm if wk > 4 else sans).text(str(d), x + .13 * IN, y + .47 * IN, 34, num if wk > 4 else INK)
    a, b = GX + first * CW, GX + (first + dim) * CW
    grid = "".join(f"M{GX + c*CW:.2f} {y:.2f}v{RH:.2f}" for c in range(first + 1, first + dim))
    out.append(f'<path d="{grid}" stroke="{line}" stroke-width="2"/>')
    rect(a, y, b - a, RH, f'fill="none" stroke="{line}" stroke-width="2"')

out.append("</svg>")
open(OUT, "w").write("\n".join(out))
