"""TikTok research — search-index discovery only.

TikTok's Research API is restricted to approved non-profit academic researchers; the Display/Login Kit APIs only cover the authorised user's own videos. No free authorised search for this use case.
Therefore this adapter uses search-engine-indexed public pages (site:tiktok...) and is
reported as LIMITED: titles/snippets/age only, no engagement metrics.
"""
from .search_backed import SearchBackedAdapter


class TikTokSearchIndex(SearchBackedAdapter):
    platform = "tiktok"
