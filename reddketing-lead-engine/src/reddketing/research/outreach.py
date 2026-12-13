"""Ready-to-send outreach message for each lead (Reddit, X or LinkedIn DM).

Facts used, all from public data; nothing is invented:
- the person: the first named founder or decision-maker (else "there");
- the subreddit: the lead's relevant subreddit with the most members (member counts come from the
  Arctic Shift archive; Reddit's own "weekly visitors" figure is not available to automated readers);
- the competitor: one of the lead's competitors that is verifiably mentioned in that subreddit in the
  last 12 months. When none can be verified, the message does not claim any competitor is on Reddit.

The message is only a draft in the sheet: nothing is sent, nobody is contacted.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta

from ..utils.normalize import normalize_name

logger = logging.getLogger(__name__)

NA_VALUES = {"", "not publicly available", "none identified from public sources", "not found in public sources"}


def subreddit_members(arctic, name: str, cache: dict | None = None) -> int | None:
    name = name.strip().removeprefix("r/").strip("/ ")
    if not name:
        return None
    if cache is not None and name.lower() in cache:
        return cache[name.lower()]
    data = arctic._get("subreddits/search", {"subreddit": name, "limit": 1})
    members = None
    for row in data or []:
        if str(row.get("display_name", name)).lower() == name.lower() and row.get("subscribers") is not None:
            members = int(row["subscribers"])
            break
    if cache is not None and data is not None:
        cache[name.lower()] = members
    return members


def biggest_subreddit(arctic, names: list[str], cache: dict | None = None) -> tuple[str, int | None]:
    """The subreddit with the most members; the first one listed when no counts could be read."""
    names = [n.strip().removeprefix("r/").strip("/ ") for n in names if n and n.strip()]
    best, best_n = (names[0] if names else ""), None
    for n in names:
        m = subreddit_members(arctic, n, cache)
        if m is not None and (best_n is None or m > best_n):
            best, best_n = n, m
    return best, best_n


def competitor_seen(arctic, competitors: list[str], subreddit: str, after: date) -> tuple[str, int]:
    """The first competitor (in the order given, usually biggest first) mentioned in the subreddit."""
    for comp in competitors:
        data = arctic.keyword_posts(subreddit, comp, after)
        if not data:
            continue
        pat = re.compile(rf"\b{re.escape(comp)}\b", re.I)
        hits = sum(1 for it in data if pat.search(f"{it.get('title', '')} {it.get('selftext', '')}"))
        if hits:
            return comp, hits
    return "", 0


def gather_facts(profile, arctic, settings, today: date, cache: dict | None = None) -> dict:
    cfg = settings.get("reddit_signals", {}) or {}
    subs = [s.name for s in profile.extraction.reddit.subreddits][: int(cfg.get("outreach_subreddits", 3))]
    sub, members = biggest_subreddit(arctic, subs, cache)
    comps = split_names(", ".join(profile.extraction.competitors))[: int(cfg.get("outreach_competitors", 3))]
    comp, hits = ("", 0)
    if sub and comps:
        after = today - timedelta(days=int(cfg.get("presence_lookback_days", 365)))
        comp, hits = competitor_seen(arctic, comps, sub, after)
    return {"subreddit": sub, "members": members, "competitor": comp, "competitor_posts": hits}


def split_names(text: str) -> list[str]:
    out = []
    for part in re.split(r"[,\n;]", text or ""):
        part = re.sub(r"\s*\(.*?\)\s*", " ", part).strip()
        if part and part.lower() not in NA_VALUES:
            out.append(part)
    return out


HONORIFICS = {"dr", "mr", "mrs", "ms", "miss", "prof", "sir", "dame"}
LEGAL_SUFFIX = re.compile(r"(,?\s+(inc|llc|ltd|limited|gmbh|pvt|private|co|plc|s\.?a|b\.?v)\.?)+$", re.I)


def first_name(names_text: str) -> str:
    for n in split_names(names_text):
        n = n.split(":")[0].split("—")[0].strip()
        words = [w for w in n.split() if w.lower().rstrip(".") not in HONORIFICS]
        if words and normalize_name(words[0]) and words[0][0].isalpha():
            w = words[0].rstrip(".,")
            return w[0].upper() + w[1:]
    return ""


def display_company(name: str) -> str:
    """'Flourish Science Inc (Flourish)' -> 'Flourish Science'; 'MDDHosting LLC' -> 'MDDHosting'."""
    name = re.sub(r"\s*\(.*?\)", "", name or "").strip()
    name = LEGAL_SUFFIX.sub("", name).strip(" ,")
    return name.strip(" ,") or name


def members_text(n: int | None) -> str:
    if not n:
        return ""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".0M", "M")
    if n >= 1_000:
        return f"{round(n / 1_000)}K"
    return str(n)


def outreach_message(company: str, person: str, facts: dict, *, absent_from_reddit: bool = False) -> str:
    """One short DM. Only states what the facts support."""
    company = display_company(company)
    hi = f"Hey {person}," if person else "Hey there,"
    sub = (facts or {}).get("subreddit", "")
    if not sub:
        return (f"{hi} I think {company} has a real opportunity on Reddit: the people who'd use it are already "
                f"asking for recommendations there, and we can get {company} into those conversations. "
                f"Lmk if you think it's worth a shot.")
    size = members_text(facts.get("members"))
    reach = f"r/{sub} has about {size} members" if size else f"r/{sub} is full of"
    audience = (f"{reach}, which is exactly the audience we can target for you" if size
                else f"{reach} exactly the people we can target for you")
    comp = facts.get("competitor")
    if comp:
        opener = (f"{hi} I've seen your competitor {comp} getting talked about on Reddit and I think "
                  f"{company} should be there too.")
    elif absent_from_reddit:
        opener = f"{hi} I noticed {company} isn't showing up on Reddit yet, and I think you should be."
    else:
        opener = f"{hi} I think {company} should be growing on Reddit."
    return f"{opener} {audience}. Lmk if you think it's worth a shot."
