"""Reddit research.

Primary: Arctic Shift public API (verified working 2026-11-30, no key, rate-limited;
we pause between calls and back off on its 'Timeout. Maybe slow down' replies).
Optional: Reddit's official OAuth API (application-only) when REDDIT_CLIENT_ID /
REDDIT_CLIENT_SECRET are set — Reddit now requires approval for new API apps.
Unauthenticated reddit.com/.json returns 403 from cloud IPs and is NOT used.

Engagement is normalised against each subreddit's own median over the same window
and against post age (posts younger than min_age_hours are skipped because their
scores have not matured in the archive).
"""
from __future__ import annotations

import re
import statistics
import time
from datetime import datetime, timedelta, timezone

from ...config import env
from ...util.http import HttpError, request
from ...util.log import get_logger
from ...util.timeutil import hours_since
from ..models import Adapter, AdapterResult, ResearchItem

log = get_logger("reddit")


RECURRING_RE = re.compile(r"sign up here|weekly (thread|check)|daily (thread|check)|megathread|monthly (thread|check)", re.I)


def _clean_posts(posts: list[dict], min_age_hours: float) -> list[dict]:
    out = []
    for p in posts:
        if RECURRING_RE.search(p.get("title") or ""):
            continue
        if p.get("over_18") or p.get("stickied") or p.get("distinguished"):
            continue
        if (p.get("selftext") or "") in ("[removed]", "[deleted]") or p.get("removed_by_category"):
            continue
        if hours_since(p["created_utc"]) < min_age_hours:
            continue
        out.append(p)
    return out


def to_items(posts: list[dict], access_method: str, top_n: int) -> list[ResearchItem]:
    if not posts:
        return []
    scores = [max(0, int(p.get("score") or 0)) for p in posts]
    comments = [max(0, int(p.get("num_comments") or 0)) for p in posts]
    med_score = max(1.0, statistics.median(scores))
    med_comments = max(1.0, statistics.median(comments))
    ranked = []
    for p in posts:
        age = hours_since(p["created_utc"])
        score, ncom = max(0, int(p.get("score") or 0)), max(0, int(p.get("num_comments") or 0))
        rel = (score / med_score + ncom / med_comments) / 2
        ranked.append((rel, p, age, score, ncom))
    ranked.sort(key=lambda t: t[0], reverse=True)
    items = []
    for rel, p, age, score, ncom in ranked[:top_n]:
        sub = p.get("subreddit", "")
        url = f"https://www.reddit.com/r/{sub}/comments/{p['id']}/"
        items.append(ResearchItem(
            platform="reddit", access_method=access_method, url=url, title=p.get("title", ""),
            snippet=(p.get("selftext") or "")[:400], community=f"r/{sub}",
            published_at=datetime.fromtimestamp(p["created_utc"], timezone.utc).isoformat(timespec="seconds"),
            metrics={"score": score, "comments": ncom}, age_hours=age,
            baseline={"median_score": med_score, "median_comments": med_comments, "sample": len(posts)},
            reliability="high",
            metadata={"is_self": bool(p.get("is_self")), "flair": p.get("link_flair_text"),
                      "relative_engagement": round(rel, 2)},
        ))
    return items


class RedditArcticShift(Adapter):
    platform = "reddit"
    access_method = "arctic_shift_api"

    def _fetch(self, sub: str, after: datetime, before: datetime, limit: int) -> list[dict]:
        cfg = self.settings.research["reddit"]
        params = {"subreddit": sub, "after": after.strftime("%Y-%m-%dT%H:%M:%S"),
                  "before": before.strftime("%Y-%m-%dT%H:%M:%S"), "limit": limit, "sort": "desc"}
        for attempt in range(4):
            try:
                resp = request("GET", f"{cfg['arctic_shift_base']}/posts/search", params=params, retries=2, timeout=60)
                data = resp.json()
            except HttpError as exc:
                # Arctic Shift answers overload with HTTP 422 + "Timeout. Maybe slow down a bit".
                if exc.status == 422 and "slow down" in exc.body.lower():
                    time.sleep(6 * (attempt + 1))
                    continue
                raise
            if data.get("error"):
                if "slow down" in str(data["error"]).lower() or "timeout" in str(data["error"]).lower():
                    time.sleep(5 * (attempt + 1))
                    continue
                raise HttpError(f"Arctic Shift error: {data['error']}")
            return data.get("data") or []
        raise HttpError("Arctic Shift kept timing out")

    def collect(self) -> AdapterResult:
        cfg = self.settings.research["reddit"]
        now = datetime.now(timezone.utc)
        after = now - timedelta(days=cfg["window_days"])
        before = now - timedelta(hours=cfg["min_age_hours"])
        result = AdapterResult(self.platform, self.access_method, "ok")
        errors = []
        for tier, subs in cfg["subreddits"].items():
            for sub in subs:
                try:
                    posts = _clean_posts(self._fetch(sub, after, before, cfg["per_subreddit_limit"]), cfg["min_age_hours"])
                    result.items.extend(to_items(posts, self.access_method, top_n=12 if tier == "core" else 6))
                except Exception as exc:  # noqa: BLE001 — one subreddit failing must not stop the rest
                    errors.append(f"r/{sub}: {exc}")
                time.sleep(cfg.get("request_pause_seconds", 2))
        if errors:
            result.error = "; ".join(errors[:6])
            result.status = "ok" if result.items else "error"
        result.notes = f"{len(result.items)} posts kept from {sum(len(v) for v in cfg['subreddits'].values())} subreddits"
        return result


class RedditOfficial(Adapter):
    """Reddit Data API (OAuth, application-only). Only runs when credentials exist."""
    platform = "reddit"
    access_method = "reddit_official_api"

    def collect(self) -> AdapterResult:
        cid, secret = env("REDDIT_CLIENT_ID"), env("REDDIT_CLIENT_SECRET")
        if not (cid and secret):
            return AdapterResult(self.platform, self.access_method, "skipped", notes="REDDIT_CLIENT_ID/SECRET not set")
        token = request("POST", "https://www.reddit.com/api/v1/access_token", auth=(cid, secret),
                        data={"grant_type": "client_credentials"}).json()["access_token"]
        headers = {"Authorization": f"bearer {token}", "User-Agent": "rezenit-research/1.0"}
        result = AdapterResult(self.platform, self.access_method, "ok")
        for sub in self.settings.research["reddit"]["subreddits"]["core"]:
            data = request("GET", f"https://oauth.reddit.com/r/{sub}/top", params={"t": "week", "limit": 50},
                           headers=headers).json()
            posts = [c["data"] for c in data.get("data", {}).get("children", [])]
            result.items.extend(to_items(_clean_posts(posts, 24), self.access_method, top_n=10))
            time.sleep(1)
        return result
