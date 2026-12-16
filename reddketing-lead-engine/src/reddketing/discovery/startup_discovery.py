"""Collects raw discovery items from free sources and the search API, then extracts candidates."""
from __future__ import annotations

import logging
from datetime import date

from ..models import Candidate, CandidateExtraction
from ..providers.llm_provider import LLMConfigError, LLMError
from ..providers.news_feeds import FeedItem, FreeSources
from ..providers.search_provider import SearchProvider
from ..research.prompts import DISCOVERY_SYSTEM, discovery_user_prompt
from ..utils.normalize import is_hobby_host, is_non_company_domain, root_domain
from .candidate_filter import name_matches_domain
from .search_engine import plan_discovery_queries

logger = logging.getLogger(__name__)


def collect_launch_items(settings, free: FreeSources, search: SearchProvider, run_date: date,
                         n_queries: int, salt: str = "", include_free: bool = True) -> list[FeedItem]:
    items: list[FeedItem] = []
    if include_free:
        items += free.hacker_news_launches(int(settings.get("discovery.hacker_news_min_points", 150)))
        items += free.product_hunt()
    for category, query in plan_discovery_queries(settings.categories, run_date, n_queries, salt):
        for r in search.search(query):
            items.append(FeedItem(r.title, r.url, r.snippet, r.published, f"search:{category}", "search"))
    return items


class DiscoveryFailed(LLMError):
    """No batch of discovery items could be read by the LLM."""


def extract_candidates(llm, items: list[FeedItem], blocklist: set[str], *, batch_size: int = 45,
                       funding: bool = False) -> list[Candidate]:
    """LLM turns noisy items into named companies. Item URLs are mapped back deterministically."""
    out: list[Candidate] = []
    batches = failed = 0
    last_error = ""
    for start in range(0, len(items), batch_size):
        batch = items[start:start + batch_size]
        batches += 1
        try:
            result = llm.complete_json(DISCOVERY_SYSTEM, discovery_user_prompt(batch), CandidateExtraction)
        except LLMConfigError:
            raise
        except LLMError as exc:
            logger.warning("candidate extraction failed for a batch: %s", exc)
            failed, last_error = failed + 1, str(exc)
            continue
        for c in result.candidates:
            if c.audience in ("enterprise_only", "deep_tech_or_hardware"):
                continue  # no Reddit-reachable audience: not worth paying to research
            if "india" in (c.country or "").lower():
                continue  # the owner does not want Indian companies
            if c.sells_subscription == "no":
                continue  # no recurring plan (physical goods, marketplace, one-time sale): never a lead
            idx = [int(i[1:]) for i in c.item_ids if i.startswith("I") and i[1:].isdigit() and int(i[1:]) < len(batch)]
            refs = [batch[i] for i in idx]
            website = c.website or ""
            # An item URL is the company's site only if its domain matches the company name; otherwise it
            # is the article or listing that mentioned the company (news site, job board, directory).
            item_hosts = {root_domain(r.url) for r in refs}
            if website and root_domain(website) in item_hosts and not name_matches_domain(c.name, website):
                website = ""
            for r in refs:
                if not website and not is_non_company_domain(r.url, blocklist) and name_matches_domain(c.name, r.url):
                    website = r.url
            if website and (is_non_company_domain(website, blocklist) or is_hobby_host(website)):
                website = ""
            hint = {}
            if c.is_funding_announcement:
                hint = {"round": c.funding_round, "amount_usd": c.funding_amount_usd,
                        "date": c.announcement_date or (refs[0].published if refs else ""),
                        "headline": refs[0].title if refs else "", "source_url": refs[0].url if refs else "",
                        "publisher": refs[0].source if refs else ""}
            out.append(Candidate(
                name=c.name.strip(), website=website, domain=root_domain(website) if website else "",
                discovery_channels=sorted({r.source for r in refs}) or ["unknown"],
                discovery_urls=[r.url for r in refs][:5], discovery_note=c.why_relevant[:300],
                funding_hint=hint, is_funding_lead=funding or c.is_funding_announcement, audience=c.audience,
                is_ai=c.is_ai_product, subscription_hint=c.sells_subscription, country_hint=c.country or ""))
    if batches and failed == batches:
        raise DiscoveryFailed(f"every discovery batch failed ({failed}/{batches}); last error: {last_error}")
    return out
