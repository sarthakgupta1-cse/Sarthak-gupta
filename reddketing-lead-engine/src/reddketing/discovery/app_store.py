"""Apps from Apple's US App Store top-grossing charts (free, no key, no search credits or LLM calls).

A top-grossing rank in a US category is direct evidence of meaningful revenue, and the app's ratings
count is one of the engine's own $50K/month signals (1K+ ratings). Apple's lookup API gives each app's
developer and website. Only mid-sized apps are taken: at least `min_ratings` ratings (proof of scale) and
at most `max_ratings` (bigger apps are household names that the research step would reject as too well
known). Games are never included.
"""
from __future__ import annotations

import logging
import re
from datetime import date

from ..discovery.search_engine import daily_rng
from ..models import Candidate
from ..utils.normalize import is_hobby_host, is_non_company_domain, root_domain

logger = logging.getLogger(__name__)

CHART_URL = "https://itunes.apple.com/us/rss/topgrossingapplications/limit={limit}/genre={genre}/json"
LOOKUP_URL = "https://itunes.apple.com/lookup"
# App Store genre ids (US store). Games (6014) are deliberately absent.
DEFAULT_GENRES = {
    "Productivity": 6007, "Education": 6017, "Health & Fitness": 6013, "Photo & Video": 6008,
    "Business": 6000, "Utilities": 6002, "Lifestyle": 6012, "Finance": 6015, "Graphics & Design": 6027,
    "Developer Tools": 6026, "Music": 6011, "Reference": 6006,
}
# Pages that are not a company's own site, even though developers list them as their website.
NOT_A_SITE = {"apple.com", "linktr.ee", "notion.so", "google.com", "sites.google.com", "carrd.co", "bio.link",
              "beacons.ai", "instagram.com", "facebook.com", "x.com", "twitter.com", "tiktok.com", "github.com"}
AI_WORDS = re.compile(r"\b(ai|a\.i\.|gpt|chatbot|artificial intelligence|machine learning|llm)\b", re.I)


def product_name(track_name: str) -> str:
    """'Speak: Language Learning' -> 'Speak'; 'Otter - Transcribe Voice Notes' -> 'Otter'."""
    name = re.split(r"\s*[:|–—]\s*|\s+-\s+", track_name or "", maxsplit=1)[0].strip()
    return name[:80] or (track_name or "").strip()[:80]


def _chart(free, genre_id: int, limit: int) -> list[str]:
    resp = free._get(CHART_URL.format(limit=limit, genre=genre_id))
    if resp is None:
        return []
    try:
        entries = resp.json().get("feed", {}).get("entry", []) or []
    except ValueError:
        return []
    if isinstance(entries, dict):  # a chart with one entry
        entries = [entries]
    return [str(e.get("id", {}).get("attributes", {}).get("im:id", "")) for e in entries if isinstance(e, dict)]


def _lookup(free, ids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for k in range(0, len(ids), 150):
        resp = free._get(LOOKUP_URL, params={"id": ",".join(ids[k:k + 150]), "country": "us"})
        if resp is None:
            continue
        try:
            for rec in resp.json().get("results", []) or []:
                if isinstance(rec, dict) and rec.get("trackId"):
                    out[str(rec["trackId"])] = rec
        except ValueError:
            continue
    return out


def to_candidate(rec: dict, genre: str, rank: int) -> Candidate:
    name = product_name(rec.get("trackName", ""))
    site = rec.get("sellerUrl") or ""
    ratings = int(rec.get("userRatingCount") or 0)
    stars = rec.get("averageUserRating")
    desc = re.sub(r"\s+", " ", rec.get("description") or "").strip()
    is_ai = bool(AI_WORDS.search(rec.get("trackName", "")) or AI_WORDS.search(desc[:600]))
    record = (f"Apple App Store (US) listing for {rec.get('trackName', name)} by {rec.get('sellerName') or rec.get('artistName', '')}: "
              f"ranked #{rank} on the US top-grossing chart for {genre}; {ratings:,} ratings"
              f"{f', average {stars:.1f} stars' if isinstance(stars, (int, float)) else ''}; "
              f"price {rec.get('formattedPrice', 'Free')} to download (revenue comes from in-app purchases or subscriptions); "
              f"category {rec.get('primaryGenreName', genre)}; developer website {site or 'not listed'}. "
              f"{desc[:1500]}")
    return Candidate(
        name=name, website=site, domain=root_domain(site) if site else "",
        discovery_channels=["App Store top grossing"], discovery_urls=[rec.get("trackViewUrl", "")],
        discovery_note=f"US App Store top grossing #{rank} in {genre}, {ratings:,} ratings: {desc[:200]}"[:300],
        audience="consumer", is_ai=is_ai, subscription_hint="unknown",
        directory_record=record, directory_name="Apple App Store (US)", directory_url=rec.get("trackViewUrl", ""))


def app_store_candidates(free, settings, run_date: date, known, limit: int, salt: str = "") -> list[Candidate]:
    """Up to `limit` app makers from the US top-grossing charts that are not already in the database."""
    if limit <= 0:
        return []
    genres = settings.get("discovery.app_store_genres") or DEFAULT_GENRES
    min_r = int(settings.get("discovery.app_store_min_ratings", 1000))
    max_r = int(settings.get("discovery.app_store_max_ratings", 25000))
    chart_size = int(settings.get("discovery.app_store_chart_size", 100))
    blocklist = settings.non_company_domains | NOT_A_SITE

    ranked: dict[str, tuple[str, int]] = {}  # app id -> (genre, best rank)
    for genre, gid in genres.items():
        for rank, app_id in enumerate(_chart(free, int(gid), chart_size), 1):
            if app_id and (app_id not in ranked or rank < ranked[app_id][1]):
                ranked[app_id] = (genre, rank)
    if not ranked:
        return []
    info = _lookup(free, list(ranked))

    # One candidate per developer (their best-ranked app); skip giants, tiny apps and apps without a website.
    best: dict[str, tuple[dict, str, int]] = {}
    for app_id, rec in info.items():
        genre, rank = ranked.get(app_id, ("", 999))
        dev = (rec.get("sellerName") or rec.get("artistName") or "").strip().lower()
        if not dev or (dev in best and best[dev][2] <= rank):
            continue
        best[dev] = (rec, genre, rank)
    pool = []
    for rec, genre, rank in best.values():
        ratings = int(rec.get("userRatingCount") or 0)
        site = rec.get("sellerUrl") or ""
        if not (min_r <= ratings <= max_r) or not site:
            continue
        if is_non_company_domain(site, blocklist) or is_hobby_host(site):
            continue
        pool.append(to_candidate(rec, genre, rank))

    rng = daily_rng(run_date, "appstore" + salt)
    rng.shuffle(pool)  # rotate so each pass looks at different apps
    pool.sort(key=lambda c: not c.is_ai)  # AI apps first
    out = []
    for c in pool:
        if not c.domain or known(c.name, c.domain):
            continue
        out.append(c)
        if len(out) >= limit:
            break
    logger.info("App Store candidates", extra={"data": {"charted": len(ranked), "eligible": len(pool), "taken": len(out)}})
    return out
