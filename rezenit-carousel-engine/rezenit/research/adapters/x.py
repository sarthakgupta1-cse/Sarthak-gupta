"""X (Twitter) research.

The X API's free tier does not include search; recent search requires a paid plan.
If you have access, set X_BEARER_TOKEN and the official adapter is used (public
metrics included). Otherwise: search-index discovery, marked limited.
"""
from __future__ import annotations

from ...config import env
from ...util.http import request
from ..models import Adapter, AdapterResult, ResearchItem
from .search_backed import SearchBackedAdapter


class XOfficial(Adapter):
    platform = "x"
    access_method = "x_api_v2_recent_search"

    def collect(self) -> AdapterResult:
        token = env("X_BEARER_TOKEN")
        if not token:
            return AdapterResult(self.platform, self.access_method, "skipped", notes="X_BEARER_TOKEN not set (paid API)")
        data = request("GET", "https://api.x.com/2/tweets/search/recent", headers={"Authorization": f"Bearer {token}"},
                       params={"query": "(nofap OR \"quit porn\" OR \"porn addiction\") -is:retweet lang:en",
                               "max_results": 50, "tweet.fields": "public_metrics,created_at"}).json()
        result = AdapterResult(self.platform, self.access_method, "ok")
        for t in data.get("data", []):
            pm = t.get("public_metrics", {})
            result.items.append(ResearchItem(
                platform="x", access_method=self.access_method, url=f"https://x.com/i/web/status/{t['id']}",
                title=t["text"][:280], published_at=t.get("created_at"),
                metrics={"likes": pm.get("like_count"), "shares": pm.get("retweet_count"),
                         "comments": pm.get("reply_count"), "views": pm.get("impression_count")},
                reliability="high"))
        return result


class XSearchIndex(SearchBackedAdapter):
    platform = "x"
