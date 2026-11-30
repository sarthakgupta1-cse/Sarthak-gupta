"""Originality checks against research sources (copied wording) and day-level duplication."""
from __future__ import annotations

from ..util.text import ngrams, similarity, words


def copied_sequences(text: str, sources: list[str], n: int = 6) -> list[str]:
    mine = ngrams(words(text), n)
    hits = []
    for src in sources:
        common = mine & ngrams(words(src), n)
        hits.extend(" ".join(g) for g in common)
    return hits


def originality_score(car_text: str, sources: list[str], past_hooks: list[str]) -> float:
    """1.0 = fully original. Penalises copied n-grams and closeness to past hooks."""
    copied = len(copied_sequences(car_text, sources, 5))
    closest = max((similarity(car_text[:200], h) for h in past_hooks), default=0.0)
    return round(max(0.0, 1.0 - 0.15 * copied - 0.6 * max(0.0, closest - 0.2)), 2)


def day_conflicts(carousels: list[dict], threshold: float = 0.5) -> list[tuple[str, str, float]]:
    """Pairs of carousels in the same day whose topics/hooks overlap too much."""
    out = []
    for i, a in enumerate(carousels):
        for b in carousels[i + 1:]:
            s = max(similarity(a["topic"], b["topic"]), similarity(a["hook"], b["hook"]))
            if s >= threshold:
                out.append((a["id"], b["id"], round(s, 2)))
    return out
