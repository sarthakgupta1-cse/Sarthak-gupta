"""Shared research data model and adapter base class."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

PLATFORMS = ["reddit", "instagram", "tiktok", "x", "facebook", "pinterest", "youtube", "threads"]


@dataclass
class ResearchItem:
    platform: str
    access_method: str
    url: str
    title: str
    snippet: str = ""
    community: str = ""            # subreddit / channel / site section — never a personal username
    published_at: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)   # ONLY values the source returned
    age_hours: float | None = None
    baseline: dict[str, float] = field(default_factory=dict)  # community norms used for relative scoring
    reliability: str = "medium"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return hashlib.sha1(f"{self.platform}|{self.url}".encode()).hexdigest()[:16]


@dataclass
class AdapterResult:
    platform: str
    access_method: str
    status: str                    # ok | limited | unavailable | error | skipped
    items: list[ResearchItem] = field(default_factory=list)
    error: str | None = None
    notes: str = ""


class Adapter:
    platform: str = ""
    access_method: str = ""

    def __init__(self, settings, store, search=None):
        self.settings = settings
        self.store = store
        self.search = search

    def collect(self) -> AdapterResult:  # pragma: no cover - interface
        raise NotImplementedError
