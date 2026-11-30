"""Facebook research — search-index discovery only.

Facebook public-content search (Meta Content Library / CrowdTangle successor) is limited to approved researchers. The Graph API cannot search public posts.
Therefore this adapter uses search-engine-indexed public pages (site:facebook...) and is
reported as LIMITED: titles/snippets/age only, no engagement metrics.
"""
from .search_backed import SearchBackedAdapter


class FacebookSearchIndex(SearchBackedAdapter):
    platform = "facebook"
