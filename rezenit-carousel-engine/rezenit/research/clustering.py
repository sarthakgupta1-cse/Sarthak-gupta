"""Lightweight topic clustering + heuristic annotation (no ML dependencies).

cluster_id = "<topic_family>:<anchor keyword>", so the same theme found on several
platforms lands in one cluster and earns cross-platform confirmation.
"""
from __future__ import annotations

import re
from collections import Counter

from ..util.text import content_words


def topic_family(text: str, families: dict[str, list[str]]) -> tuple[str, str]:
    low = text.lower()
    best, best_hits, anchor = "misc", 0, ""
    for fam, kws in families.items():
        hits = [k for k in kws if k in low]
        if len(hits) > best_hits:
            best, best_hits, anchor = fam, len(hits), hits[0]
    return best, anchor


def cluster_id(text: str, families: dict[str, list[str]]) -> str:
    fam, anchor = topic_family(text, families)
    if fam == "misc":
        words = sorted(content_words(text))
        anchor = words[0] if words else "general"
    return f"{fam}:{anchor}"


def hook_type(title: str) -> str:
    t = title.strip()
    low = t.lower()
    if re.match(r"^\d+\s", t) or re.search(r"\b\d+\s+(signs|ways|things|reasons|mistakes|habits|rules|lessons|tips)\b", low):
        return "number-list"
    if re.match(r"^(day|week|month|year)\s*\d+", low) or re.search(r"\b\d+\s+(days|weeks|months|years)\b", low):
        return "milestone"
    if low.startswith(("unpopular opinion", "stop ", "don't ", "nobody ", "the truth", "hot take")):
        return "contrarian"
    if t.endswith("?"):
        return "challenge-question"
    if low.startswith(("how i", "i finally", "i realized", "what i learned")):
        return "realization"
    if low.startswith(("i ", "my ", "i'm ", "im ")):
        return "relatable-pain"
    if low.startswith(("why ", "what happens", "the reason")):
        return "curiosity"
    return "statement"


_EMOTIONS = {
    "hope": ["finally", "clean", "proud", "progress", "milestone", "better", "free", "grateful", "streak"],
    "struggle": ["relapse", "failed", "can't", "cant", "again", "help", "struggling", "lost", "stuck"],
    "shame": ["ashamed", "shame", "disgusting", "guilt", "embarrass"],
    "loneliness": ["alone", "lonely", "nobody", "isolated"],
    "humor": ["lol", "meme", "funny", "lmao", "😂"],
    "anger": ["hate", "angry", "sick of", "tired of"],
    "curiosity": ["why", "how", "science", "study", "research", "brain"],
}


def emotional_angle(text: str) -> str:
    low = text.lower()
    counts = Counter({k: sum(low.count(w) for w in ws) for k, ws in _EMOTIONS.items()})
    top, n = counts.most_common(1)[0]
    return top if n else "neutral"


def content_format(platform: str, metadata: dict) -> str:
    if platform == "reddit":
        return "text-post" if metadata.get("is_self") else "link-or-image-post"
    return {"youtube": "video", "tiktok": "short-video", "instagram": "carousel-or-reel", "pinterest": "pin",
            "x": "short-text", "threads": "short-text", "facebook": "post"}.get(platform, "post")
