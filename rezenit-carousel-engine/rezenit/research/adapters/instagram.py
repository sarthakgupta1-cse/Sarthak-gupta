"""Instagram research — search-index discovery only.

Instagram's Graph API only exposes hashtag search for a Business/Creator account linked to an approved Meta app (ig_hashtag_search, 30 hashtags per 7 days), and returns no metrics for other accounts' posts. No free authorised search for this use case.
Therefore this adapter uses search-engine-indexed public pages (site:instagram...) and is
reported as LIMITED: titles/snippets/age only, no engagement metrics.
"""
from .search_backed import SearchBackedAdapter


class InstagramSearchIndex(SearchBackedAdapter):
    platform = "instagram"
