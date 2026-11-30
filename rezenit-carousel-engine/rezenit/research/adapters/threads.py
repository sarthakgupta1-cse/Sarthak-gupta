"""Threads research.

Meta's Threads API offers keyword search, but it needs an approved app with the
threads_keyword_search permission. If THREADS_ACCESS_TOKEN is set, the official
endpoint is used; otherwise search-index discovery (limited).
"""
from __future__ import annotations

from ...config import env
from ...util.http import request
from ..models import Adapter, AdapterResult, ResearchItem
from .search_backed import SearchBackedAdapter


class ThreadsOfficial(Adapter):
    platform = "threads"
    access_method = "threads_keyword_search_api"

    def collect(self) -> AdapterResult:
        token = env("THREADS_ACCESS_TOKEN")
        if not token:
            return AdapterResult(self.platform, self.access_method, "skipped",
                                 notes="THREADS_ACCESS_TOKEN not set (requires Meta app review)")
        result = AdapterResult(self.platform, self.access_method, "ok")
        for q in ("quit porn", "porn addiction", "nofap"):
            data = request("GET", "https://graph.threads.net/v1.0/keyword_search",
                           params={"q": q, "search_type": "TOP", "fields": "id,text,permalink,timestamp",
                                   "access_token": token}).json()
            for t in data.get("data", []):
                result.items.append(ResearchItem(
                    platform="threads", access_method=self.access_method, url=t.get("permalink", ""),
                    title=(t.get("text") or "")[:280], published_at=t.get("timestamp"), reliability="medium",
                    metadata={"query": q}))
        return result


class ThreadsSearchIndex(SearchBackedAdapter):
    platform = "threads"
