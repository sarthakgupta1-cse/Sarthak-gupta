"""YouTube research.

Primary: YouTube Data API v3 when YOUTUBE_API_KEY is set (free quota 10,000 units/day;
search.list = 100 units, videos.list = 1 unit). Returns real view/like/comment counts.
Fallback: search-index discovery (site:youtube.com) — limited, mostly no metrics.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ...config import env
from ...util.http import request
from ...util.timeutil import hours_since
from ..models import Adapter, AdapterResult, ResearchItem
from .search_backed import SearchBackedAdapter

API = "https://www.googleapis.com/youtube/v3"


class YouTubeDataAPI(Adapter):
    platform = "youtube"
    access_method = "youtube_data_api"

    def __init__(self, settings, store, search=None, run_index: int = 0):
        super().__init__(settings, store, search)
        self.run_index = run_index

    def collect(self) -> AdapterResult:
        key = env("YOUTUBE_API_KEY")
        if not key:
            return AdapterResult(self.platform, self.access_method, "skipped", notes="YOUTUBE_API_KEY not set")
        cfg = self.settings.research["youtube"]
        queries = cfg["queries"]
        n = cfg["max_queries_per_run"]
        picked = [queries[(self.run_index * n + i) % len(queries)] for i in range(n)]
        after = (datetime.now(timezone.utc) - timedelta(days=cfg["published_within_days"])).strftime("%Y-%m-%dT%H:%M:%SZ")
        result = AdapterResult(self.platform, self.access_method, "ok")
        for q in picked:
            found = request("GET", f"{API}/search", params={
                "key": key, "part": "snippet", "q": q, "type": "video", "order": "viewCount",
                "publishedAfter": after, "maxResults": 15, "safeSearch": "strict", "relevanceLanguage": "en"}).json()
            ids = [i["id"]["videoId"] for i in found.get("items", []) if i.get("id", {}).get("videoId")]
            if not ids:
                continue
            vids = request("GET", f"{API}/videos", params={"key": key, "part": "snippet,statistics",
                                                           "id": ",".join(ids)}).json()
            batch = []
            for v in vids.get("items", []):
                st, sn = v.get("statistics", {}), v["snippet"]
                published = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
                metrics = {k: int(st[s]) for k, s in (("views", "viewCount"), ("likes", "likeCount"),
                                                      ("comments", "commentCount")) if s in st}
                batch.append(ResearchItem(
                    platform="youtube", access_method=self.access_method,
                    url=f"https://www.youtube.com/watch?v={v['id']}", title=sn["title"],
                    snippet=sn.get("description", "")[:400], community=sn.get("channelTitle", ""),
                    published_at=published.isoformat(), metrics=metrics,
                    age_hours=hours_since(published.timestamp()), reliability="high", metadata={"query": q}))
            if batch:  # baseline = median views of this query's result set
                views = sorted(i.metrics.get("views", 0) for i in batch)
                med = max(1, views[len(views) // 2])
                for i in batch:
                    i.baseline = {"median_views": med, "sample": len(batch)}
            result.items.extend(batch)
        return result


class YouTubeSearchIndex(SearchBackedAdapter):
    platform = "youtube"
