"""Social profile links for a lead, as bare URLs (owner request, 2026-12-19).

One "Social Links" cell holds every profile we found, one URL per line, with no names in front:
people's LinkedIn first, then the company's own profiles in a fixed platform order. Company
profiles come only from links on the company's own pages (never a search guess); share buttons,
single posts and login pages are skipped.
"""
from __future__ import annotations

import re

from ..utils.text import canonical_linkedin

URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]{},;]+", re.I)

# (platform, pattern, canonical form). Patterns match one profile, not a post or a share dialog.
_PATTERNS: list[tuple[str, re.Pattern, str]] = [
    ("linkedin", re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/(in|company|school)/([A-Za-z0-9_\-%.]+)", re.I),
     "https://www.linkedin.com/{0}/{1}"),
    ("x", re.compile(r"https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/(?!(?:intent|share|home|hashtag|search|i|"
                     r"login|signup|explore|privacy|tos|settings)\b)([A-Za-z0-9_]{1,15})/?$", re.I),
     "https://x.com/{0}"),
    ("discord", re.compile(r"https?://(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,40})", re.I),
     "https://discord.gg/{0}"),
    ("discord", re.compile(r"https?://(?:www\.)?discord\.com/servers/([A-Za-z0-9-]{2,120})", re.I),
     "https://discord.com/servers/{0}"),
    ("youtube", re.compile(r"https?://(?:www\.|m\.)?youtube\.com/(@[A-Za-z0-9_.\-]{2,60}|(?:c|channel|user)/[A-Za-z0-9_\-]{2,60})", re.I),
     "https://www.youtube.com/{0}"),
    ("instagram", re.compile(r"https?://(?:www\.)?instagram\.com/(?!(?:p|reel|reels|explore|stories|accounts|tv)\b)"
                             r"([A-Za-z0-9_.]{2,30})/?$", re.I),
     "https://www.instagram.com/{0}"),
    ("tiktok", re.compile(r"https?://(?:www\.)?tiktok\.com/(@[A-Za-z0-9_.]{2,30})/?$", re.I), "https://www.tiktok.com/{0}"),
    ("facebook", re.compile(r"https?://(?:www\.|m\.)?(?:facebook|fb)\.com/(?!(?:sharer|share|dialog|tr|plugins|login|"
                            r"groups|events|watch|photo|story)\b)([A-Za-z0-9.\-]{2,60})/?$", re.I),
     "https://www.facebook.com/{0}"),
    ("reddit", re.compile(r"https?://(?:www\.|old\.)?reddit\.com/(r|user|u)/([A-Za-z0-9_\-]{2,40})", re.I),
     "https://www.reddit.com/{0}/{1}"),
    ("threads", re.compile(r"https?://(?:www\.)?threads\.(?:net|com)/(@[A-Za-z0-9_.]{2,30})", re.I),
     "https://www.threads.net/{0}"),
    ("bluesky", re.compile(r"https?://bsky\.app/profile/([A-Za-z0-9_.\-]{3,80})", re.I), "https://bsky.app/profile/{0}"),
    ("github", re.compile(r"https?://(?:www\.)?github\.com/(?!(?:features|about|pricing|login|signup|sponsors|"
                          r"marketplace|topics|orgs|apps|site|security|enterprise)\b)([A-Za-z0-9\-]{2,39})/?$", re.I),
     "https://github.com/{0}"),
    ("telegram", re.compile(r"https?://(?:www\.)?t\.me/([A-Za-z0-9_]{4,32})/?$", re.I), "https://t.me/{0}"),
]
ORDER = ["linkedin", "x", "discord", "youtube", "instagram", "tiktok", "facebook", "reddit", "threads", "bluesky",
         "github", "telegram"]
MAX_COMPANY_LINKS = 12


def canonical(url: str) -> tuple[str, str] | None:
    """(platform, canonical profile URL) for a social profile link, else None."""
    url = (url or "").strip()
    for platform, pat, fmt in _PATTERNS:
        m = pat.match(url)
        if not m:
            continue
        parts = [g.rstrip("/") for g in m.groups()]
        if platform == "linkedin":
            return platform, canonical_linkedin(url) if parts[0].lower() != "school" else fmt.format(*parts)
        if platform == "reddit":
            parts[0] = "user" if parts[0].lower() == "u" else parts[0].lower()
        return platform, fmt.format(*parts)
    return None


def find_social_links(html: str) -> list[str]:
    """Company profiles linked from one of its pages, in platform order, deduplicated."""
    found: dict[str, str] = {}
    for raw in re.findall(r"https?://[^\s\"'<>]+", html or ""):
        hit = canonical(raw.split("?")[0].split("#")[0])
        if hit and hit[1].lower() not in {u.lower() for u in found}:
            found[hit[1]] = hit[0]
    ranked = sorted(found.items(), key=lambda kv: ORDER.index(kv[1]))
    return [u for u, _ in ranked][:MAX_COMPANY_LINKS]


def urls_in(text: str) -> list[str]:
    """Every URL in free text such as 'Name: https://…' or 'https://discord.gg/x (Server, ~5 members)'."""
    return [u.rstrip(".:") for u in URL_RE.findall(str(text or ""))]


def merge(*groups) -> list[str]:
    """Join URL lists (or text holding URLs) into one deduplicated list, keeping the first spelling."""
    seen, out = set(), []
    for g in groups:
        for u in (urls_in(g) if isinstance(g, str) else g or []):
            hit = canonical(u)
            u = hit[1] if hit else u
            key = u.lower().rstrip("/")
            if u and key not in seen:
                seen.add(key)
                out.append(u)
    return out


def cell(urls: list[str]) -> str:
    return "\n".join(urls)


# One link per cell (owner request, 2026-12-19): a column per platform, numbered when a lead has
# more than one ("LinkedIn URL", "LinkedIn URL 2", ...). Columns are created only when needed and
# kept together just before "Public Business Email".
LABELS = {"linkedin": "LinkedIn", "x": "X", "discord": "Discord", "youtube": "YouTube", "instagram": "Instagram",
          "tiktok": "TikTok", "facebook": "Facebook", "reddit": "Reddit", "threads": "Threads",
          "bluesky": "Bluesky", "github": "GitHub", "telegram": "Telegram", "other": "Other"}
_PLATFORM_ORDER = ORDER + ["other"]
_BY_LABEL = {v: k for k, v in LABELS.items()}
COLUMN_RE = re.compile(r"^(%s) URL(?: (\d+))?$" % "|".join(re.escape(v) for v in LABELS.values()))
ANCHOR = "Public Business Email"  # social columns sit just before this column


def platform_of(url: str) -> str:
    hit = canonical(url)
    return hit[0] if hit else "other"


def column_name(platform: str, n: int) -> str:
    return f"{LABELS[platform]} URL" + (f" {n}" if n > 1 else "")


def is_social_column(name: str) -> bool:
    return bool(COLUMN_RE.match(name or ""))


def column_key(name: str) -> tuple[int, int]:
    m = COLUMN_RE.match(name)
    return (_PLATFORM_ORDER.index(_BY_LABEL[m.group(1)]), int(m.group(2) or 1))


def to_columns(urls: list[str]) -> dict[str, str]:
    """{'LinkedIn URL': ..., 'LinkedIn URL 2': ..., 'X URL': ...} for a lead's merged link list."""
    counts: dict[str, int] = {}
    out = {}
    for u in urls:
        p = platform_of(u)
        counts[p] = counts.get(p, 0) + 1
        out[column_name(p, counts[p])] = u
    return out


def from_row(row: dict) -> list[str]:
    """The links held in a row's social columns, in column order."""
    cols = sorted((k for k in row if is_social_column(k) and str(row.get(k) or "").startswith("http")), key=column_key)
    return [str(row[k]).strip() for k in cols]


def place_columns(header: list[str], needed: list[str]) -> list[tuple[int, str]]:
    """(index, name) inserts, applied in order, that add the missing social columns to a header.

    New columns go right after the last social column that sorts before them, else just before
    the anchor column (or at the end when the tab has no anchor)."""
    header = list(header)
    inserts = []
    for name in sorted(set(needed) - set(header), key=column_key):
        social = [(i, h) for i, h in enumerate(header) if is_social_column(h)]
        before = [i for i, h in social if column_key(h) < column_key(name)]
        if before:
            idx = max(before) + 1
        elif social:
            idx = social[0][0]
        elif ANCHOR in header:
            idx = header.index(ANCHOR)
        else:
            idx = len(header)
        header.insert(idx, name)
        inserts.append((idx, name))
    return inserts


def _handle(url: str) -> str:
    """The profile's name part, lower-case letters and digits only."""
    path = url.split("://", 1)[-1].split("/", 1)[-1]
    return re.sub(r"[^a-z0-9]", "", path.split("/")[-1].lower())


def company_profiles(links: list[str], company_name: str, domain: str) -> list[str]:
    """At most one profile per platform that is the company's own.

    Company pages also link testimonial authors, investors, partners and single videos, so a link
    is kept only when its handle contains the company's name or domain stem, or when it is the only
    link for that platform on the page. People's LinkedIn profiles (/in/) are left to contact research."""
    from ..utils.normalize import core_name
    stems = {s for s in (core_name(company_name or ""), re.sub(r"[^a-z0-9]", "", (domain or "").split(".")[0].lower()))
             if len(s) >= 3}
    by_platform: dict[str, list[str]] = {}
    for u in links:
        p = platform_of(u)
        if p == "other" or (p == "linkedin" and "/in/" in u):
            continue
        by_platform.setdefault(p, []).append(u)
    out = []
    for p in ORDER:
        cands = by_platform.get(p, [])
        named = [u for u in cands if any(s in _handle(u) for s in stems)]
        if p == "discord":
            named = named or cands[:1]  # invites are random codes; Discord itself confirmed it
        pick = named[:1] or (cands if len(cands) == 1 else [])
        out += pick
    return out
