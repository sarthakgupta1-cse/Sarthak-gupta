"""One research refresh: run all eight platform adapters, validate, store, cluster,
score and (optionally) annotate the strongest new items with the LLM."""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from ..llm import LLMClient, LLMError
from ..util.log import get_logger
from ..util.timeutil import iso
from . import clustering, trend_scorer
from .adapters.facebook import FacebookSearchIndex
from .adapters.instagram import InstagramSearchIndex
from .adapters.monid import ENDPOINTS as MONID_PLATFORMS, MonidAdapter, MonidHub
from .adapters.pinterest import PinterestSearchIndex
from .adapters.reddit import RedditArcticShift, RedditOfficial
from .adapters.threads import ThreadsOfficial, ThreadsSearchIndex
from .adapters.tiktok import TikTokSearchIndex
from .adapters.x import XOfficial, XSearchIndex
from .adapters.youtube import YouTubeDataAPI, YouTubeSearchIndex
from .models import PLATFORMS, AdapterResult
from .source_validator import sanitize_item
from .websearch import BraveSearch

log = get_logger("research")

SEARCH_INDEX = {"instagram": InstagramSearchIndex, "tiktok": TikTokSearchIndex, "x": XSearchIndex,
                "facebook": FacebookSearchIndex, "pinterest": PinterestSearchIndex, "threads": ThreadsSearchIndex,
                "youtube": YouTubeSearchIndex}


def plan_search_queries(settings, run_index: int, platforms: list[str]) -> dict[str, list[str]]:
    """Rotate topics across runs so every platform/topic pair gets covered over a few days."""
    ws = settings.research["web_search"]
    topics = ws["topics"]
    per_run = ws["queries_per_run"]
    plan: dict[str, list[str]] = defaultdict(list)
    for i in range(per_run):
        platform = platforms[i % len(platforms)]
        topic = topics[(run_index * per_run + i) % len(topics)]
        plan[platform].append(topic)
    return plan


def build_adapters(settings, store, search, run_index: int):
    adapters = [RedditArcticShift(settings, store), RedditOfficial(settings, store),
                YouTubeDataAPI(settings, store, run_index=run_index), XOfficial(settings, store),
                ThreadsOfficial(settings, store)]
    plan = plan_search_queries(settings, run_index, list(SEARCH_INDEX))
    for platform, cls in SEARCH_INDEX.items():
        adapters.append(cls(settings, store, search, queries=plan.get(platform, [])))
    hub = MonidHub(settings, store, run_index=run_index)       # one parallel batch of free Monid calls
    adapters += [MonidAdapter(settings, store, hub, p) for p in MONID_PLATFORMS]
    return adapters


def store_items(store, settings, result: AdapterResult) -> int:
    kw = settings.research["relevance_keywords"]
    families = settings.creative["topic_families"]
    stored = 0
    now = iso()
    for raw in result.items:
        item = sanitize_item(raw, kw.get("exclude", []))
        if item is None:
            continue
        text = f"{item.title} {item.snippet}"
        rel = trend_scorer.relevance_score(text, kw)
        # Keep only items that touch our themes; broad communities need a stronger match.
        strict = item.community.lower().removeprefix("r/") in {c.lower() for c in settings.research["reddit"].get("strict_subreddits", [])}
        if rel < (0.7 if strict else 0.4):
            continue
        fam, _ = clustering.topic_family(text, families)
        existing = store.one("SELECT id, discovered_at, annotated FROM trends WHERE id=?", (item.id,))
        row = {
            "id": item.id, "platform": item.platform, "access_method": item.access_method, "source_url": item.url,
            "title": item.title, "snippet": item.snippet, "community": item.community, "topic_family": fam,
            "published_at": item.published_at, "discovered_at": existing["discovered_at"] if existing else now,
            "last_seen_at": now, "engagement_metrics": item.metrics, "metrics_available": int(bool(item.metrics)),
            "relevance_score": round(rel, 2), "content_format": clustering.content_format(item.platform, item.metadata),
            "hook_type": clustering.hook_type(item.title), "emotional_angle": clustering.emotional_angle(text),
            "cluster_id": clustering.cluster_id(text, families), "reliability": item.reliability,
            "source_metadata": {"baseline": item.baseline, "age_hours": item.age_hours, **item.metadata},
        }
        if existing:
            row["annotated"] = existing["annotated"]
        store.upsert("trends", row, ["id"])
        stored += 1
    return stored


def rescore(store, days: int = 10) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = store.q("SELECT * FROM trends WHERE last_seen_at >= ?", (since,))
    platforms_per_cluster: dict[str, set] = defaultdict(set)
    for r in rows:
        platforms_per_cluster[r["cluster_id"]].add(r["platform"])
    from .models import ResearchItem
    for r in rows:
        meta = r["source_metadata"] or {}
        item = ResearchItem(platform=r["platform"], access_method=r["access_method"], url=r["source_url"],
                            title=r["title"], metrics=r["engagement_metrics"] or {}, baseline=meta.get("baseline") or {},
                            age_hours=meta.get("age_hours"))
        factors = trend_scorer.factor_values(item, r["relevance_score"] or 0,
                                             len(platforms_per_cluster[r["cluster_id"]]))
        s, conf = trend_scorer.score(factors)
        store.update("trends", {"id": r["id"]}, {"trend_score": s, "confidence": conf})
    return len(rows)


ANNOTATE_SYSTEM = """You analyse why social posts about habits, recovery and self-improvement get engagement.
You will receive public post titles/snippets. For each, return a JSON object with:
 id, topic (3-6 words), hook_type (one of: curiosity, unexpected-truth, contrarian, relatable-pain, misconception,
 comparison, realization, challenge-question, repeated-mistake, uncomfortable-truth, number-list, milestone, statement),
 content_format (e.g. confession, question, milestone update, list, advice, meme, debate, story, explainer),
 visual_format (best guess: text-only, image, video, carousel, meme),
 emotional_angle (one or two words), main_takeaway (<= 20 words, paraphrased; NO personal details, names or quotes),
 why_it_works (<= 25 words), suggested_angles (2 ORIGINAL carousel angles for a shame-free recovery brand; do not reuse
 the post's wording or anyone's personal story).
Return {"items": [...]}. Never include usernames or identifying details."""


def annotate(store, llm: LLMClient, limit: int = 25) -> int:
    rows = store.q("SELECT id, platform, community, title, snippet, engagement_metrics FROM trends "
                   "WHERE annotated=0 ORDER BY trend_score DESC LIMIT ?", (limit,))
    if not rows or not llm.available():
        return 0
    payload = [{"id": r["id"], "platform": r["platform"], "community": r["community"], "title": r["title"],
                "snippet": (r["snippet"] or "")[:240], "metrics": r["engagement_metrics"]} for r in rows]
    import json
    try:
        data = llm.complete_json(ANNOTATE_SYSTEM, json.dumps(payload, ensure_ascii=False), temperature=0.3,
                                 task="annotate")
    except LLMError as exc:
        log.warning("annotation skipped: %s", exc)
        return 0
    n = 0
    valid_ids = {r["id"] for r in rows}
    for a in data.get("items", []):
        if a.get("id") not in valid_ids:
            continue
        store.update("trends", {"id": a["id"]}, {
            "topic": str(a.get("topic", ""))[:80], "hook_type": str(a.get("hook_type", ""))[:40],
            "content_format": str(a.get("content_format", ""))[:40], "visual_format": str(a.get("visual_format", ""))[:40],
            "emotional_angle": str(a.get("emotional_angle", ""))[:40], "main_takeaway": str(a.get("main_takeaway", ""))[:200],
            "suggested_angles": [str(s)[:200] for s in (a.get("suggested_angles") or [])][:3],
            "annotated": 1,
            "source_metadata": {**(store.one("SELECT source_metadata FROM trends WHERE id=?", (a["id"],))["source_metadata"] or {}),
                                "why_it_works": str(a.get("why_it_works", ""))[:200]},
        })
        n += 1
    return n


def run_refresh(settings, store, use_llm: bool = True) -> dict:
    run_id = f"R{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}-{uuid.uuid4().hex[:4]}"
    run_index = int(store.get_kv("research_run_index", "0"))
    search = BraveSearch(store, settings.research["web_search"]["monthly_query_budget"])
    summary = {"run_id": run_id, "platforms": {}}
    for adapter in build_adapters(settings, store, search, run_index):
        started = iso()
        try:
            result = adapter.collect()
        except Exception as exc:  # noqa: BLE001
            result = AdapterResult(adapter.platform, adapter.access_method, "error", error=str(exc)[:500])
        stored = store_items(store, settings, result) if result.items else 0
        store.insert("research_jobs", {"run_id": run_id, "platform": result.platform, "access_method": result.access_method,
                                       "status": result.status, "items_found": len(result.items), "items_stored": stored,
                                       "started_at": started, "completed_at": iso(), "error": result.error,
                                       "notes": result.notes})
        # Keep the most informative status per platform (ok > limited > skipped/unavailable/error).
        prev = summary["platforms"].get(result.platform)
        rank = {"ok": 4, "limited": 3, "error": 2, "unavailable": 1, "skipped": 0}
        entry = {"status": result.status, "method": result.access_method, "found": len(result.items),
                 "stored": stored, "error": result.error, "notes": result.notes}
        if prev is None or rank.get(result.status, 0) > rank.get(prev["status"], 0):
            summary["platforms"][result.platform] = entry
        log.info("%-9s %-28s %-11s found=%d stored=%d %s", result.platform, result.access_method, result.status,
                 len(result.items), stored, (result.error or "")[:120])
    summary["rescored"] = rescore(store)
    summary["annotated"] = annotate(store, LLMClient(settings, store)) if use_llm else 0
    summary["brave_remaining_this_month"] = search.remaining()
    for p in PLATFORMS:
        summary["platforms"].setdefault(p, {"status": "unavailable", "method": "none", "found": 0, "stored": 0})
    store.set_kv("research_run_index", str(run_index + 1))
    store.set_kv("last_research_run", iso())
    return summary
