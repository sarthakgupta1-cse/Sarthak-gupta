"""Brave Search API client with a monthly query budget (tracked in the research DB).

This is the legitimate discovery path for platforms without free, authorised search
APIs: it reads what a public search engine has indexed. It returns titles, URLs,
snippets and age — NOT engagement metrics (except YouTube view counts that Brave
sometimes includes), and every item is labelled access_method=brave_search_index.
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..config import env
from ..util.http import HttpError, request
from ..util.log import get_logger

log = get_logger("websearch")
URL = "https://api.search.brave.com/res/v1/web/search"


class BudgetExceeded(RuntimeError):
    pass


class BraveSearch:
    provider = "brave"

    def __init__(self, store, monthly_budget: int = 900):
        self.store = store
        self.monthly_budget = monthly_budget
        self.key = env("BRAVE_SEARCH_API_KEY")

    def available(self) -> bool:
        return bool(self.key)

    def _period(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def remaining(self) -> int:
        return max(0, self.monthly_budget - self.store.usage(self.provider, self._period()))

    def search(self, query: str, count: int = 10, freshness: str | None = "pw") -> list[dict]:
        if not self.key:
            raise RuntimeError("BRAVE_SEARCH_API_KEY not set")
        if self.remaining() <= 0:
            raise BudgetExceeded(f"Brave monthly budget of {self.monthly_budget} queries reached")
        params = {"q": query, "count": count, "safesearch": "strict", "text_decorations": 0}
        if freshness:
            params["freshness"] = freshness
        self.store.bump_usage(self.provider, self._period())
        try:
            resp = request("GET", URL, params=params, retries=2,
                           headers={"Accept": "application/json", "X-Subscription-Token": self.key})
        except HttpError as exc:
            if exc.status == 422:
                log.warning("Brave rejected query %r", query)
                return []
            raise
        data = resp.json()
        out = []
        for r in (data.get("web") or {}).get("results", []):
            out.append({"title": r.get("title", ""), "url": r.get("url", ""), "description": r.get("description", ""),
                        "age": r.get("age"), "page_age": r.get("page_age"),
                        "extra_snippets": r.get("extra_snippets") or [], "video": r.get("video") or {}})
        for r in (data.get("videos") or {}).get("results", []):
            out.append({"title": r.get("title", ""), "url": r.get("url", ""), "description": r.get("description", ""),
                        "age": r.get("age"), "page_age": r.get("page_age"), "extra_snippets": [],
                        "video": r.get("video") or {}})
        return out
