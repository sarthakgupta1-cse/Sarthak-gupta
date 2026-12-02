"""Pinterest research — search-index discovery only.

Pinterest API v5 search and Trends endpoints require an approved app with the relevant access tier; there is no anonymous search API.
Therefore this adapter uses search-engine-indexed public pages (site:pinterest...) and is
reported as LIMITED: titles/snippets/age only, no engagement metrics.
"""
from .search_backed import SearchBackedAdapter


class PinterestSearchIndex(SearchBackedAdapter):
    platform = "pinterest"
