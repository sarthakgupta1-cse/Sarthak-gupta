"""Search-index discovery for platforms without free, authorised search APIs.

Uses `site:<platform>` queries on Brave Search (freshness = past week). Items carry
access_method=brave_search_index, reliability=low and NO engagement metrics unless
the search API itself returned one (e.g. a YouTube view count). The scorer gives
these items a confidence-adjusted score; they are never presented as viral by
themselves — only as cross-platform confirmation of a theme.
"""
from __future__ import annotations

import re

from ...util.log import get_logger
from ..models import Adapter, AdapterResult, ResearchItem
from ..websearch import BudgetExceeded

log = get_logger("search_backed")

_AGE_RE = re.compile(r"(\d+)\s+(minute|hour|day|week|month)s?\s+ago", re.I)
_UNIT_H = {"minute": 1 / 60, "hour": 1, "day": 24, "week": 168, "month": 720}


def parse_age_hours(age: str | None) -> float | None:
    if not age:
        return None
    m = _AGE_RE.search(age)
    return float(m.group(1)) * _UNIT_H[m.group(2).lower()] if m else None


def parse_views(video: dict) -> int | None:
    v = video.get("views")
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        digits = re.sub(r"[^\d]", "", v)
        return int(digits) if digits else None
    return None


class SearchBackedAdapter(Adapter):
    access_method = "brave_search_index"
    queries_this_run: list[str] = []

    def __init__(self, settings, store, search=None, queries: list[str] | None = None):
        super().__init__(settings, store, search)
        self.queries = queries or []

    def collect(self) -> AdapterResult:
        if self.search is None or not self.search.available():
            return AdapterResult(self.platform, self.access_method, "unavailable",
                                 notes="BRAVE_SEARCH_API_KEY not set; no legitimate free source for this platform")
        site = self.settings.research["web_search"]["platform_sites"][self.platform]
        result = AdapterResult(self.platform, self.access_method, "limited",
                               notes="search-engine index only; engagement metrics unavailable")
        for q in self.queries:
            try:
                rows = self.search.search(f"site:{site} {q}", count=10,
                                          freshness=self.settings.research["web_search"].get("freshness"))
            except BudgetExceeded as exc:
                result.error = str(exc)
                break
            except Exception as exc:  # noqa: BLE001
                result.error = str(exc)
                continue
            for r in rows:
                metrics = {}
                views = parse_views(r.get("video") or {})
                if views is not None:
                    metrics["views"] = views
                snippet = " ".join([r.get("description", "")] + r.get("extra_snippets", [])[:2])
                result.items.append(ResearchItem(
                    platform=self.platform, access_method=self.access_method, url=r["url"], title=r["title"],
                    snippet=snippet, community=site, published_at=r.get("page_age"), metrics=metrics,
                    age_hours=parse_age_hours(r.get("age")), reliability="low",
                    metadata={"query": q}))
        if result.error and not result.items:
            result.status = "error"
        return result
