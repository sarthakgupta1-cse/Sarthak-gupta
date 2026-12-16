"""The company's Discord server, when its own website links to one.

Only links on the company's pages count (never a search guess). Each invite is checked against
Discord's public invite endpoint (no login), which also gives the server name and member count;
expired or invalid invites are dropped.
"""
from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)
INVITE = re.compile(r"https?://(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,40})", re.I)
SERVER_PAGE = re.compile(r"https?://(?:www\.)?discord\.com/servers/[A-Za-z0-9-]{2,120}", re.I)
API = "https://discord.com/api/v10/invites/{code}?with_counts=true"


def find_discord_links(html: str) -> list[str]:
    """Invite codes as canonical discord.gg links, then any discord.com/servers pages."""
    out: dict[str, None] = {}
    for code in INVITE.findall(html or ""):
        out.setdefault(f"https://discord.gg/{code}", None)
    for url in SERVER_PAGE.findall(html or ""):
        out.setdefault(url, None)
    return list(out)[:3]


def describe(free, links: list[str]) -> str:
    """'https://discord.gg/x (Server name, ~1,234 members)'; empty if nothing valid was linked."""
    for url in links:
        m = re.match(r"https://discord\.gg/(.+)$", url)
        if not m:
            return url  # a discord.com/servers page: no lookup available, keep the link
        resp = free._get(API.format(code=m.group(1)))
        if resp is None:
            continue  # expired/invalid invite (404) or Discord unreachable
        try:
            data = resp.json()
        except ValueError:
            continue
        name = ((data.get("guild") or {}).get("name") or "").strip()
        members = data.get("approximate_member_count")
        bits = [b for b in (name, f"~{members:,} members" if isinstance(members, int) else "") if b]
        return f"{url} ({', '.join(bits)})" if bits else url
    return ""
