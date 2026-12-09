"""Monid free tools (https://monid.ai): TikTok, Reddit and YouTube search plus Instagram account posts.

Only the FREE "sft" (Simple Free Tools) endpoints are called; the wallet is never used.
Free tier (per workspace): 50/hour and 200/day shared by the social tools, 300/day across sft.
We keep our own daily cap far below that (research.yaml monid.daily_call_budget) and count
every call we start, so a busy day can never run into the shared limit.

A call takes ~1-4 minutes, so one research run fires all its Monid calls in parallel through
a shared hub (first adapter to collect triggers the fetch; the others read the cached result).
A 404 means "nothing found" and is not an error. Needs MONID_API_KEY; skipped without it.
"""
from __future__ import annotations

import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from ...config import env
from ...util.http import HttpError, request
from ...util.log import get_logger
from ...util.timeutil import hours_since, today_ist
from ..models import Adapter, AdapterResult, ResearchItem

log = get_logger("monid")

ACCESS = "monid_free_api"
ENDPOINTS = {"tiktok": "/free/tiktok/search", "reddit": "/free/reddit/search",
             "youtube": "/free/youtube/search", "instagram": "/free/instagram/posts"}
LIST_KEY = {"tiktok": "videos", "reddit": "posts", "youtube": "videos", "instagram": "posts"}
LIMITS = {"tiktok": 20, "reddit": 10, "youtube": 10, "instagram": 12}


def _epoch(ts) -> float | None:
    if ts in (None, ""):
        return None
    if isinstance(ts, (int, float)):
        return float(ts) / (1000 if ts > 1e12 else 1)
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _int(v) -> int:
    try:
        return max(0, int(v or 0))
    except (TypeError, ValueError):
        return 0


def _records(output) -> list[dict]:
    if isinstance(output, list):
        return [r for r in output if isinstance(r, dict)]
    if isinstance(output, dict):
        for key in ("videos", "posts", "items", "results", "data"):
            if isinstance(output.get(key), list):
                return [r for r in output[key] if isinstance(r, dict)]
    return []


def to_items(platform: str, records: list[dict], label: str) -> list[ResearchItem]:
    """Normalise records from one platform; engagement is relative to the sample's own median."""
    rows = []
    for r in records:
        url = r.get("url")
        if not url:
            continue
        likes, comments = _int(r.get("likes")), _int(r.get("comments"))
        rows.append((r, url, likes, comments, _int(r.get("views")), _int(r.get("shares"))))
    if not rows:
        return []
    med_likes = max(1.0, statistics.median(x[2] for x in rows))
    med_comments = max(1.0, statistics.median(x[3] for x in rows))
    items = []
    for r, url, likes, comments, views, shares in rows:
        when = _epoch(r.get("postedAt"))
        author = r.get("author")
        handle = (author.get("handle") or author.get("displayName")) if isinstance(author, dict) else author
        community = (f"r/{r['subreddit']}" if r.get("subreddit") else
                     r.get("channel") if isinstance(r.get("channel"), str) else
                     f"@{handle}" if handle else label)
        text = r.get("text") or ""
        title = r.get("title") or text.split("\n")[0][:160] or label
        metrics = {k: v for k, v in (("likes", likes), ("comments", comments), ("views", views), ("shares", shares)) if v}
        rel = (likes / med_likes + comments / med_comments) / 2
        items.append(ResearchItem(
            platform=platform, access_method=ACCESS, url=url, title=title, snippet=text[:400], community=community,
            published_at=(datetime.fromtimestamp(when, timezone.utc).isoformat(timespec="seconds") if when else None),
            metrics=metrics, age_hours=(hours_since(when) if when else None),
            baseline={"median_likes": med_likes, "median_comments": med_comments, "sample": len(rows)},
            reliability="high" if metrics else "medium",
            metadata={"query": label, "relative_engagement": round(rel, 2),
                      "duration_seconds": r.get("durationSeconds"), "media_type": r.get("mediaType")},
        ))
    return items


class MonidHub:
    """Plans, budgets and runs one research run's Monid calls in parallel; adapters read the results."""

    def __init__(self, settings, store, run_index: int = 0, runner=None, sleep=time.sleep):
        self.cfg = settings.research.get("monid") or {}
        self.store = store
        self.run_index = run_index
        self.key = env("MONID_API_KEY")
        self.runner = runner or self._call
        self.sleep = sleep
        self.results: dict[str, list[tuple[str, int | str, list[dict]]]] | None = None
        self.notes = ""
        self._lock = threading.Lock()

    # ---- planning -------------------------------------------------------------------------------
    def plan(self) -> list[tuple[str, dict, str]]:
        c, out = self.cfg, []
        per_run = c.get("per_run", {})
        within = c.get("posted_within", "this-week")
        for platform, list_key, field in (("tiktok", "tiktok_queries", "query"), ("reddit", "reddit_queries", "query"),
                                          ("youtube", "youtube_queries", "query"),
                                          ("instagram", "instagram_handles", "handle")):
            pool = c.get(list_key) or []
            n = min(int(per_run.get(platform, 0)), len(pool))
            for i in range(n):
                value = pool[(self.run_index * n + i) % len(pool)]
                body = {field: value, "limit": min(int(c.get("limit", 10)), LIMITS[platform])}
                if platform in ("tiktok", "reddit") and within:
                    body["postedWithin"] = within
                out.append((platform, body, value))
        return out

    def _budget(self, wanted: int) -> int:
        day = today_ist().isoformat()
        used = int(self.store.get_kv(f"monid_calls_{day}", "0"))
        allowed = max(0, min(wanted, int(self.cfg.get("daily_call_budget", 40)) - used))
        self.store.set_kv(f"monid_calls_{day}", str(used + allowed))
        return allowed

    # ---- calling --------------------------------------------------------------------------------
    def _call(self, platform: str, body: dict) -> tuple[int | str, list[dict]]:
        base = self.cfg.get("base", "https://api.monid.ai").rstrip("/")
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        timeout = float(self.cfg.get("timeout_seconds", 420))
        data = request("POST", f"{base}/v1/run", retries=1, timeout=timeout, headers=headers,
                       json={"provider": "sft", "endpoint": ENDPOINTS[platform], "input": {"body": body}}).json()
        # Long runs come back RUNNING with a runId; poll until done (bounded by timeout_seconds).
        waited = 0.0
        poll = float(self.cfg.get("poll_seconds", 15))
        while str(data.get("status", "")).upper() in ("RUNNING", "PENDING", "QUEUED") and data.get("runId"):
            if waited >= timeout:
                raise RuntimeError(f"run {data['runId']} still {data['status']} after {int(waited)}s")
            self.sleep(poll)
            waited += poll
            data = request("GET", f"{base}/v1/runs/{data['runId']}", retries=2, timeout=60, headers=headers).json()
        if str(data.get("status", "")).upper() not in ("COMPLETED", "SUCCEEDED"):
            raise RuntimeError(f"run ended {data.get('status')}")
        status = (data.get("providerResponse") or {}).get("httpStatus") or data.get("status")
        if status == 404:
            return 404, []
        price = ((data.get("price") or {}).get("amount") or {}).get("value", 0)
        if price:
            raise RuntimeError(f"Monid endpoint {ENDPOINTS[platform]} is no longer free; refusing to use it")
        return status, _records(data.get("output"))

    def fetch(self) -> dict:
        with self._lock:
            if self.results is not None:
                return self.results
            self.results = {p: [] for p in ENDPOINTS}
            plan = self.plan()
            allowed = self._budget(len(plan))
            if allowed < len(plan):
                self.notes = f"daily Monid budget reached: ran {allowed}/{len(plan)} planned calls"
            plan = plan[:allowed]
            if not plan:
                return self.results

            def one(job):
                platform, body, label = job
                try:
                    status, recs = self.runner(platform, body)
                    return platform, label, status, recs
                except (HttpError, RuntimeError, ValueError) as exc:
                    log.warning("monid %s %r failed: %s", platform, label, exc)
                    return platform, label, f"error: {str(exc)[:200]}", []

            with ThreadPoolExecutor(max_workers=int(self.cfg.get("max_workers", 6))) as pool:
                for platform, label, status, recs in pool.map(one, plan):
                    self.results[platform].append((label, status, recs))
            return self.results


class MonidAdapter(Adapter):
    access_method = ACCESS

    def __init__(self, settings, store, hub: MonidHub, platform: str):
        super().__init__(settings, store)
        self.hub = hub
        self.platform = platform

    def collect(self) -> AdapterResult:
        if not self.hub.key:
            return AdapterResult(self.platform, ACCESS, "skipped", notes="MONID_API_KEY not set")
        if not self.hub.cfg.get("enabled", True):
            return AdapterResult(self.platform, ACCESS, "skipped", notes="monid disabled in research.yaml")
        calls = self.hub.fetch().get(self.platform, [])
        if not calls:
            return AdapterResult(self.platform, ACCESS, "skipped", notes=self.hub.notes or "no calls planned this run")
        items, errors = [], []
        for label, status, recs in calls:
            if isinstance(status, str) and status.startswith("error"):
                errors.append(f"{label}: {status}")
            items += to_items(self.platform, recs, label)
        status = "ok" if items else ("error" if errors and len(errors) == len(calls) else "limited")
        notes = "; ".join(f"{label}={len(recs)}" for label, _, recs in calls)
        return AdapterResult(self.platform, ACCESS, status, items=items,
                             error="; ".join(errors)[:500] or None, notes=(notes + (" | " + self.hub.notes if self.hub.notes else ""))[:500])
