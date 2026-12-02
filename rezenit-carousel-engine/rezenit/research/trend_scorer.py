"""Trend scoring (0–100) with confidence adjustment for missing metrics.

Factors and default weights (configurable):
  velocity       25%  engagement per hour since posting
  relative       20%  engagement vs the community's own median over the same window
  relevance      20%  keyword relevance to Rezenit's themes
  recency        15%  exponential decay, ~4-day half-life feel
  share_comment  10%  discussion depth (comments relative to score/views)
  cross_platform 10%  same cluster seen on other platforms this week

Missing factors are NOT filled with guesses. The raw score is the weighted mean of
the factors that exist; confidence = share of total weight that was measurable;
final trend_score = raw * (0.5 + 0.5 * confidence).
"""
from __future__ import annotations

import math

from .models import ResearchItem

WEIGHTS = {"velocity": 0.25, "relative": 0.20, "relevance": 0.20, "recency": 0.15,
           "share_comment": 0.10, "cross_platform": 0.10}


def relevance_score(text: str, kw: dict) -> float:
    low = text.lower()
    if any(t in low for t in kw.get("exclude", [])):
        return 0.0
    score = 0.0
    if any(t in low for t in kw.get("core", [])):
        score = 1.0
    elif any(t in low for t in kw.get("strong", [])):
        score = 0.7
    elif any(t in low for t in kw.get("adjacent", [])):
        score = 0.45
    # Bonus for multiple hits, capped.
    hits = sum(1 for group in ("core", "strong", "adjacent") for t in kw.get(group, []) if t in low)
    return min(1.0, score + 0.05 * max(0, hits - 1))


def factor_values(item: ResearchItem, relevance: float, cross_platforms: int = 1) -> dict[str, float | None]:
    m, b = item.metrics, item.baseline
    f: dict[str, float | None] = {k: None for k in WEIGHTS}
    f["relevance"] = relevance
    if item.age_hours is not None:
        f["recency"] = math.exp(-item.age_hours / (24 * 4))
    age = max(1.0, item.age_hours or 0) if item.age_hours is not None else None

    if item.platform == "reddit" and "score" in m:
        eng = m["score"] + 2 * m.get("comments", 0)
        if age:
            f["velocity"] = min(1.0, math.log10(1 + eng / age) / math.log10(1 + 30))
        if b.get("median_score"):
            rel = (m["score"] / b["median_score"] + m.get("comments", 0) / max(1, b.get("median_comments", 1))) / 2
            f["relative"] = min(1.0, math.log2(1 + rel) / math.log2(1 + 20))
        f["share_comment"] = min(1.0, (m.get("comments", 0) / (m["score"] + 1)) / 0.6) * 0.5 + \
            min(1.0, math.log10(1 + m.get("comments", 0)) / 2.5) * 0.5
    elif "views" in m:
        if age:
            f["velocity"] = min(1.0, math.log10(1 + m["views"] / age) / 4.0)
        if b.get("median_views"):
            f["relative"] = min(1.0, math.log2(1 + m["views"] / b["median_views"]) / math.log2(1 + 20))
        if m.get("comments") is not None and m["views"]:
            f["share_comment"] = min(1.0, (m["comments"] / m["views"]) / 0.01)
    elif "likes" in m and m.get("likes") is not None:
        if age:
            f["velocity"] = min(1.0, math.log10(1 + m["likes"] / age) / 3.0)
        if m.get("comments") is not None and m.get("shares") is not None:
            f["share_comment"] = min(1.0, (m["comments"] + m["shares"]) / (m["likes"] + 1) / 0.5)
    f["cross_platform"] = min(1.0, (cross_platforms - 1) / 3) if cross_platforms >= 1 else None
    return f


def score(factors: dict[str, float | None], weights: dict[str, float] = WEIGHTS) -> tuple[float, float]:
    total_w = sum(weights.values())
    avail = {k: v for k, v in factors.items() if v is not None}
    w_avail = sum(weights[k] for k in avail)
    if not w_avail:
        return 0.0, 0.0
    raw = sum(weights[k] * v for k, v in avail.items()) / w_avail
    confidence = w_avail / total_w
    return round(100 * raw * (0.5 + 0.5 * confidence), 1), round(confidence, 2)
