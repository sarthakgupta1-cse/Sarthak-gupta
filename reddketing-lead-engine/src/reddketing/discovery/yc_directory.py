"""Y Combinator companies, from the free yc-oss dataset (a daily copy of ycombinator.com/companies).

No search credits or LLM calls: each record already has the website, location, team size, hiring
status and tags. Only active, US-based, software companies are taken; Reddit-friendly audiences come
first (consumers, developers, creators, marketers), then AI products, teams of 30+ and companies
that are hiring.
"""
from __future__ import annotations

import logging
import re
from datetime import date

from ..discovery.search_engine import daily_rng
from ..models import Candidate
from ..utils.normalize import root_domain

logger = logging.getLogger(__name__)
DATASET = "https://yc-oss.github.io/api/companies/all.json"
SKIP_TAGS = {"hard tech", "hardware", "robotics", "biotech", "medical devices", "space exploration",
             "aerospace", "defense", "manufacturing", "climate", "energy", "drug discovery", "semiconductors",
             "government", "construction", "agriculture", "nonprofit"}
SKIP_INDUSTRIES = {"Industrials", "Government"}
SKIP_SUBINDUSTRY = ("Drug Discovery", "Therapeutics", "Diagnostics", "Supply Chain", "Construction", "Insurance",
                    "Banking", "Healthcare IT", "Healthcare Services", "Legal", "Defense", "Energy")
# Buyers who research on Reddit: consumers, developers, creators, marketers, small teams.
REDDIT_FRIENDLY = {"consumer", "developer tools", "productivity", "marketing", "sales", "design tools", "design",
                   "education", "ai-enhanced learning", "gaming", "video", "entertainment", "consumer finance",
                   "personal finance", "health & wellness", "consumer health services", "fitness", "travel",
                   "community", "social", "creator economy", "open source", "e-commerce", "advertising",
                   "collaboration", "no-code", "recruiting", "investing", "ai assistant", "generative ai", "api"}
ENTERPRISE_TAGS = {"enterprise", "enterprise software", "compliance", "govtech", "regtech", "supply chain",
                   "logistics", "healthcare it", "insurance", "legaltech", "legal", "industrial", "proptech"}
AI_TAG = re.compile(r"\b(ai|artificial intelligence|generative ai|machine learning|llm|ai assistant|"
                    r"conversational ai|computer vision|nlp)\b", re.I)


def is_us(record: dict) -> bool:
    return any("United States" in r for r in record.get("regions") or [])


def _year(batch: str) -> int:
    m = re.search(r"(20\d\d)", batch or "")
    return int(m.group(1)) if m else 0


def eligible(rec: dict, max_team: int) -> bool:
    if rec.get("status") != "Active" or rec.get("nonprofit") or rec.get("top_company") or not rec.get("website"):
        return False
    if not is_us(rec) or any("India" in r for r in rec.get("regions") or []):
        return False
    if rec.get("industry") in SKIP_INDUSTRIES or any(k in (rec.get("subindustry") or "") for k in SKIP_SUBINDUSTRY):
        return False
    tags = {t.lower() for t in rec.get("tags") or []}
    if tags & SKIP_TAGS:
        return False
    team = rec.get("team_size") or 0
    return 2 <= team <= max_team


def to_candidate(rec: dict) -> Candidate:
    tags = rec.get("tags") or []
    words = " ".join(tags + (rec.get("industries") or []))
    is_ai = bool(AI_TAG.search(words) or AI_TAG.search(rec.get("one_liner") or ""))
    inds = " ".join(rec.get("industries") or []) + " " + (rec.get("subindustry") or "")
    audience = ("consumer" if "Consumer" in inds else "developer" if "Engineering, Product and Design" in inds
                or "Developer Tools" in words else "unknown")
    team = rec.get("team_size") or 0
    record = (f"Y Combinator startup directory record for {rec['name']}: YC batch {rec.get('batch', '')}; "
              f"status {rec.get('status', '')}; team size {team} employees; location {rec.get('all_locations', '')}; "
              f"currently hiring: {'yes' if rec.get('isHiring') else 'no'}; industries: "
              f"{', '.join(rec.get('industries') or [])}; tags: {', '.join(tags)}; website {rec['website']}. "
              f"{rec.get('one_liner', '')}. {(rec.get('long_description') or '')[:1500]}")
    return Candidate(name=rec["name"].strip(), website=rec["website"], domain=root_domain(rec["website"]),
                     discovery_channels=["Y Combinator directory"], discovery_urls=[rec.get("url", "")],
                     discovery_note=f"YC {rec.get('batch', '')}: {rec.get('one_liner', '')}"[:300],
                     audience=audience, is_ai=is_ai,
                     subscription_hint="yes" if "SaaS" in tags else "unknown",
                     country_hint="United States", yc_batch=rec.get("batch", ""), yc_url=rec.get("url", ""),
                     directory_record=record)


def yc_candidates(free, settings, run_date: date, known, limit: int, salt: str = "") -> list[Candidate]:
    """Up to `limit` YC companies not already in the database (`known(name, domain)` -> bool)."""
    if limit <= 0:
        return []
    resp = free._get(settings.get("discovery.yc_dataset_url", DATASET))
    if resp is None:
        return []
    try:
        records = resp.json()
    except ValueError:
        free.errors.append("YC dataset: not valid JSON")
        return []
    max_team = int(settings.get("size_limits.max_employees", 500))
    pool = [r for r in records if isinstance(r, dict) and eligible(r, max_team)]
    rng = daily_rng(run_date, "yc" + salt)
    rng.shuffle(pool)  # rotate within each rank so runs don't all start with the same companies

    def rank(r):
        team = r.get("team_size") or 0
        tags = {t.lower() for t in r.get("tags") or []} | {i.lower() for i in r.get("industries") or []}
        return (bool(tags & REDDIT_FRIENDLY) and not tags & ENTERPRISE_TAGS,
                bool(AI_TAG.search(" ".join((r.get("tags") or []) + [r.get("one_liner") or ""]))),
                team >= 30, bool(r.get("isHiring")), _year(r.get("batch", "")) >= 2021)
    pool.sort(key=rank, reverse=True)
    out: list[Candidate] = []
    for rec in pool:
        c = to_candidate(rec)
        if not c.domain or known(c.name, c.domain):
            continue
        out.append(c)
        if len(out) >= limit:
            break
    logger.info("YC directory candidates", extra={"data": {"eligible": len(pool), "taken": len(out)}})
    return out
