"""Signs that a company is an established business, used when revenue is not publicly estimable.

A company with enough of these is assumed to make at least the $50K MRR floor. The assumption is
labelled as such everywhere it is shown; no revenue figure is invented.
"""
from __future__ import annotations

import re

from ..models import CompanyProfile

# Real evidence of a business big enough to assume $50K MRR. Public pricing, press mentions and vague
# "partnerships" do not count: nearly every subscription product has them.
EVIDENCE_FLOORS = {"app_ratings_count": 1_000, "monthly_traffic": 100_000}
TINY_PHRASES = re.compile(r"\b(solo founder|one-person|one person|indie (developer|maker|hacker)|"
                          r"small team|side project|husband and wife|two-person|2-person)\b", re.I)


def scale_signals(p: CompanyProfile) -> list[str]:
    """Evidence that lets the engine assume at least $50K MRR (owner rule, 2026-12-16): 10,000+ users,
    30+ employees, 2+ high-paying open roles, $1M+ raised, 1,000+ app ratings or 100K+ monthly visits."""
    ex = p.extraction
    found: list[str] = []
    users = max_signal(p, "total_users", "paying_customers", "business_customers")
    if users >= 10_000:
        found.append(f"{users:,.0f} users (10,000+ users is taken as at least $50K MRR)")
    employees = max_signal(p, "employees")
    if employees >= 30:
        found.append(f"{employees:,.0f} employees")
    roles = high_paying_roles(p)
    if len(roles) >= 2:
        found.append(f"hiring for {len(roles)} high-paying roles ({', '.join(roles[:3])})")
    total_funding = ex.funding.total_funding_usd or ex.funding.latest_amount_usd or 0
    if total_funding >= 1_000_000:
        found.append(f"raised ${total_funding / 1e6:,.1f}M")
    for kind, floor in EVIDENCE_FLOORS.items():
        val = max_signal(p, kind)
        if val >= floor:
            found.append(f"{kind.replace('_', ' ')}: {val:,.0f}")
    return found


def tiny_business(p: CompanyProfile) -> str:
    """Why the company's own data says it is very small; empty if nothing says so."""
    ex = p.extraction
    employees = [s.numeric_value for s in ex.signals if s.signal_type == "employees" and s.numeric_value]
    if employees and max(employees) < 10:
        return f"{max(employees):,.0f} employees"
    ratings = [s.numeric_value for s in ex.signals
               if s.signal_type in ("app_ratings_count", "reviews_count") and s.numeric_value is not None]
    if ratings and max(ratings) < 50:
        return f"only {max(ratings):,.0f} reviews/ratings"
    for s in ex.signals:
        m = TINY_PHRASES.search(s.value_text or "")
        if m:
            return f'"{m.group(0)}"'
    m = TINY_PHRASES.search(ex.research_notes or "")
    return f'"{m.group(0)}"' if m else ""


USER_COUNT_TYPES = ("total_users", "paying_customers", "business_customers", "app_downloads")


def max_signal(p: CompanyProfile, *types: str) -> float:
    return max((s.numeric_value or 0 for s in p.extraction.signals if s.signal_type in types), default=0)


def high_paying_roles(p: CompanyProfile) -> list[str]:
    """Open senior/specialist roles that cite a real source (titles, de-duplicated)."""
    ids = {d.id for d in p.sources}
    seen: dict[str, None] = {}
    for r in p.extraction.open_roles:
        if r.high_paying and r.source_id in ids and r.title.strip():
            seen.setdefault(r.title.strip()[:80], None)
    return list(seen)


def strong_scale(p: CompanyProfile, min_employees: int = 30, min_roles: int = 2) -> bool:
    """Owner rules: 10,000+ users, 30+ employees, or hiring for several high-paying roles."""
    return (has_10k_users(p) or max_signal(p, "employees") >= min_employees
            or len(high_paying_roles(p)) >= min_roles)


def has_10k_users(p: CompanyProfile) -> bool:
    """Owner rule: about 10,000 active users means at least $50K MRR can be assumed."""
    return max_signal(p, "total_users", "paying_customers", "business_customers") >= 10_000


def size_exclusion(p: CompanyProfile, settings) -> str:
    """Reason the company is too large (or owned by another company) to prospect; empty if it fits."""
    lim = settings.get("size_limits", {}) or {}
    ex = p.extraction
    from ..utils.normalize import is_hobby_host
    if is_hobby_host(p.domain or "") or is_hobby_host(getattr(p, "website", "") or ""):
        return "Side project on free hosting, not an operating business"
    users = max_signal(p, *USER_COUNT_TYPES)
    if users >= float(lim.get("max_users", 100_000)):
        return f"Too large: {users:,.0f}+ users/customers/downloads (limit {lim.get('max_users', 100_000):,})"
    mid = p.revenue.mrr_mid
    if mid and p.revenue.confidence.value != "Assumed" and mid > float(lim.get("max_mrr_usd", 5_000_000)):
        return f"Too large: estimated MRR ${mid / 1e6:,.1f}M (limit ${float(lim.get('max_mrr_usd', 5e6)) / 1e6:,.0f}M)"
    funding_cap = lim.get("max_total_funding_usd")  # null = no funding limit
    funding = ex.funding.total_funding_usd or 0
    if funding_cap and funding >= float(funding_cap):
        return f"Too large: ${funding / 1e6:,.0f}M total funding"
    employees = max_signal(p, "employees")
    if employees >= float(lim.get("max_employees", 500)):
        return f"Too large: {employees:,.0f} employees"
    traffic = max_signal(p, "monthly_traffic")
    if traffic >= float(lim.get("max_monthly_traffic", 2_000_000)):
        return f"Too large: {traffic:,.0f} monthly visits"
    domain = (p.domain or "").lower()
    if any(domain == d or domain.endswith("." + d) for d in lim.get("big_company_domains", [])):
        return f"Product of a large company ({domain})"
    if lim.get("exclude_owned_by_other_company", True) and (ex.parent_company or "").strip():
        return f"Owned by {ex.parent_company.strip()}"
    return ""


def below_floor_by_own_data(p: CompanyProfile, floor_usd: float) -> bool:
    """Evidence-based estimate exists and its upper bound is under the floor: don't assume otherwise."""
    rev = p.revenue
    return (rev.mrr_high is not None and rev.mrr_high > 0 and rev.mrr_high < floor_usd
            and rev.confidence.value in ("High", "Medium", "Low"))


def assume_floor(p: CompanyProfile, floor_usd: float, signals: list[str]) -> None:
    """Mark the profile as assumed to make at least `floor_usd` MRR, keeping any evidence it has."""
    rev = p.revenue
    prior = (f"Evidence-based estimate was {rev.confidence.value.lower()}"
             + (f" ({rev.calculation})" if rev.calculation else "") + ". ") if rev.mrr_low else ""
    rev.method = "Assumed minimum"
    rev.calculation = (f"{prior}Assumed at least ${floor_usd:,.0f} MRR from business-scale signals: "
                       + "; ".join(signals or ["none found"]) + ". Not a measured figure.")
    rev.assumptions = [f"Revenue assumed at the ${floor_usd:,.0f}/month floor; not verified from public data"] \
        + rev.assumptions
    rev.mrr_low, rev.mrr_high, rev.arr_low, rev.arr_high = floor_usd, None, None, None
    rev.confidence = rev.confidence.__class__.ASSUMED
