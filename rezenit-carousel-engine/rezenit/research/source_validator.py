"""Validation for externally retrieved data and for the evidence bank.

1. sanitize_item(): every research item is validated before it is stored —
   URL scheme/host checks, length limits, adult-content exclusion, PII stripping.
2. verify_evidence(): checks each evidence-bank DOI resolves and its Crossref title
   matches the citation, so a typo'd DOI can never be shown on a slide.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from ..util.http import HttpError, request
from ..util.log import get_logger
from ..util.text import content_words
from .models import ResearchItem

log = get_logger("validator")

PLATFORM_HOSTS = {
    "reddit": ("reddit.com",), "instagram": ("instagram.com",), "tiktok": ("tiktok.com",),
    "x": ("x.com", "twitter.com"), "facebook": ("facebook.com", "fb.watch"), "pinterest": ("pinterest.",),
    "youtube": ("youtube.com", "youtu.be"), "threads": ("threads.net", "threads.com"),
}
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_HANDLE = re.compile(r"(?<![\w/])@[A-Za-z0-9_.]{2,30}")
_USERREF = re.compile(r"\bu/[A-Za-z0-9_-]{2,30}")


def scrub(text: str, limit: int) -> str:
    text = _EMAIL.sub("[email]", text or "")
    text = _HANDLE.sub("@[user]", text)
    text = _USERREF.sub("u/[user]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def sanitize_item(item: ResearchItem, exclude_terms: list[str]) -> ResearchItem | None:
    parsed = urlparse(item.url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    host = parsed.netloc.lower()
    allowed = PLATFORM_HOSTS.get(item.platform, ())
    if allowed and not any(h in host for h in allowed):
        return None
    item.title = scrub(item.title, 300)
    item.snippet = scrub(item.snippet, 400)
    if not item.title:
        return None
    low = f"{item.title} {item.snippet}".lower()
    if any(t in low for t in exclude_terms):
        return None
    # Never keep user handles in community names.
    if item.community.lower().startswith(("u/", "@", "user/")):
        item.community = ""
    for k, v in list(item.metrics.items()):
        if v is None or (isinstance(v, (int, float)) and v < 0):
            item.metrics.pop(k)
    return item


def verify_evidence(evidence: list[dict]) -> list[dict]:
    """Return a report row per source: ok | mismatch | unreachable | no_identifier."""
    report = []
    for e in evidence:
        row = {"id": e["id"], "short": e["short"], "status": "ok", "detail": ""}
        if e.get("level") == "practice":
            row.update(status="ok", detail="practice tool (no study cited)")
        elif e.get("doi"):
            try:
                meta = request("GET", f"https://api.crossref.org/works/{e['doi']}", retries=2,
                               headers={"User-Agent": "rezenit-source-validator/1.0"}).json()["message"]
                title = (meta.get("title") or [""])[0]
                tw = content_words(title)
                # Share of the Crossref title's words that appear in our citation (titles may omit subtitles).
                overlap = len(tw & content_words(e["citation"])) / max(1, len(tw))
                if overlap < 0.6:
                    row.update(status="mismatch", detail=f"Crossref title: {title[:120]}")
                else:
                    row["detail"] = title[:120]
            except HttpError as exc:
                try:  # some publishers are missing from Crossref but resolve at doi.org
                    r = request("HEAD", f"https://doi.org/{e['doi']}", retries=1, allow_redirects=False,
                                retry_on=set())
                    row["detail"] = f"resolves via doi.org ({r.status_code})"
                except HttpError:
                    row.update(status="unreachable", detail=str(exc))
        elif e.get("url"):
            try:
                request("GET", e["url"], retries=1, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
                row["detail"] = "url reachable"
            except HttpError as exc:
                # Some government sites block automated clients (HTTP 403); flag, don't fail.
                row.update(status="blocked" if exc.status == 403 else "unreachable", detail=str(exc))
        else:
            row.update(status="no_identifier")
        report.append(row)
    return report
