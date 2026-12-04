"""Content memory: everything already used (topics, hooks, structures, metaphors,
visual concepts, CTAs, features, sources) so new carousels don't repeat old ones."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from ..config import ROOT
from ..util.text import similarity, strip_markup
from ..util.timeutil import iso

KINDS = ("topic", "hook", "structure", "metaphor", "visual", "cta", "feature", "source", "category", "style",
         "hook_style", "hook_format", "family")
LEGACY_DIR = ROOT.parent / "rezenit-carousels" / "content"


class ContentMemory:
    def __init__(self, store):
        self.store = store

    def recent(self, kind: str, days: int, before: str | None = None, creator: str | None = None) -> list[dict]:
        since = ((date.fromisoformat(before) if before else date.today()) - timedelta(days=days)).isoformat()
        sql = "SELECT * FROM content_memory WHERE kind=? AND batch_date >= ?"
        params: list = [kind, since]
        if before:
            sql += " AND batch_date < ?"
            params.append(before)
        if creator:
            sql += " AND creator=?"
            params.append(creator)
        return self.store.q(sql + " ORDER BY batch_date DESC", params)

    def values(self, kind: str, days: int, before: str | None = None, creator: str | None = None) -> list[str]:
        return [r["value"] for r in self.recent(kind, days, before, creator)]

    def most_similar(self, text: str, kind: str, days: int, before: str | None = None) -> tuple[float, str]:
        best, match = 0.0, ""
        for v in self.values(kind, days, before):
            s = similarity(text, v)
            if s > best:
                best, match = s, v
        return best, match

    def remember(self, carousel: dict) -> None:
        c = carousel
        content = c.get("content") or {}
        slides = content.get("slides") or []
        entries = {
            "topic": [c.get("topic")], "hook": [c.get("hook")], "metaphor": [content.get("metaphor")],
            "visual": [content.get("visual_concept")], "cta": [c.get("secondary_cta"), content.get("brand_mention")],
            "feature": [c.get("feature")], "category": [c.get("category")], "style": [c.get("design_style")],
            "hook_style": [c.get("hook_style")], "hook_format": [content.get("hook_format")], "family": [c.get("topic_family")],
            "structure": [" > ".join(f"{s.get('role')}:{(s.get('visual') or {}).get('type', 'none')}" for s in slides)],
            "source": [r.get("id") for r in (c.get("research_sources") or []) if isinstance(r, dict)],
        }
        look = content.get("look") or {}
        if look:
            from ..rendering.look import FINGERPRINT_DIMS, fingerprint
            for dim in FINGERPRINT_DIMS:
                entries[f"look_{dim}"] = [look.get(dim)]
            entries["look_fingerprint"] = [fingerprint(look)]
            entries["art"] = list(look.get("art") or [])          # paintings behind story carousels
        for kind, vals in entries.items():
            for v in vals:
                if v:
                    self.store.insert("content_memory", {"carousel_id": c["id"], "batch_date": c["batch_date"],
                                                         "creator": c.get("creator"), "kind": kind,
                                                         "value": strip_markup(str(v))[:300], "created_at": iso()},
                                      ignore=True)

    def seed_legacy(self, legacy_dir: Path = LEGACY_DIR) -> int:
        """Import hooks/topics from the earlier hand-run project so they are not repeated."""
        if self.store.get_kv("legacy_seeded") == "1" or not legacy_dir.exists():
            return 0
        n = 0
        for f in sorted(legacy_dir.glob("*.json")):
            try:
                data = json.loads(f.read_text())
            except (json.JSONDecodeError, OSError):
                continue
            stem_date = f.stem[:10]
            owner = (data.get("owner") or "").lower() or None
            for i, car in enumerate(data.get("carousels", []), 1):
                slides = car.get("slides") or []
                hook = slides[0].get("title", "") if slides else ""
                for kind, val in (("hook", hook), ("topic", car.get("name") or hook)):
                    if val:
                        self.store.insert("content_memory", {
                            "carousel_id": f"legacy-{stem_date}-{owner or 'all'}-{i}", "batch_date": stem_date,
                            "creator": owner, "kind": kind, "value": strip_markup(val)[:300], "created_at": iso()},
                            ignore=True)
                        n += 1
        self.store.set_kv("legacy_seeded", "1")
        return n
