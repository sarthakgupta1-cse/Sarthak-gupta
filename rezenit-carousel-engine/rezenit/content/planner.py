"""Daily portfolio planner.

Allocates the day's slots (5 per creator) so the day is balanced before a single word is written:
  * every creator uses 5 different design styles; all 7 illustrated styles appear daily across the
    illustrated creators, and text-first creators (own `design_styles`) use each of their own layouts
  * a different category per slot (compatible with its style; text-first creators accept any category
    except their `exclude_categories`)
  * hook styles vary (max 2 per day, distinct per creator)
  * slide counts mix 5/6/7
  * save vs share secondary CTAs alternate, wording never repeats within a day
  * a preferred Rezenit feature per slot (max 2 per day)
  * a distinct research trend seed per slot (max 2 slots per topic family)

Weights = config prior × creator bias × performance lift (from real, manually
entered post metrics) × recency penalty. Randomness is seeded by the batch date,
so re-planning the same day is reproducible.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from .memory import ContentMemory


@dataclass
class SlotPlan:
    creator: str
    sequence_number: int
    design_style: str
    category: str
    hook_style: str
    slide_count: int
    secondary_cta_type: str
    secondary_cta_hint: str
    preferred_feature: str
    topic_family: str
    trend_seeds: list[dict] = field(default_factory=list)
    hook_format: str = ""          # structure of slide 1 (config/creative.yaml: hook_formats)

    def to_dict(self) -> dict:
        return asdict(self)


def _weighted_choice(rng: random.Random, options: dict[str, float]) -> str:
    items = [(k, max(0.0001, w)) for k, w in options.items()]
    total = sum(w for _, w in items)
    r = rng.uniform(0, total)
    upto = 0.0
    for k, w in items:
        upto += w
        if upto >= r:
            return k
    return items[-1][0]


def performance_lift(store, dimension: str) -> dict[str, float]:
    """Lift per value of `dimension` (category/design_style/hook_style) from REAL observations only.
    Shrunk toward 1.0 when there are few observations."""
    rows = store.q(f"""SELECT c.{dimension} AS k, p.views, p.likes, p.comments, p.shares, p.saves
                       FROM performance_observations p JOIN carousels c ON c.id = p.carousel_id
                       WHERE p.views IS NOT NULL AND p.views > 0""")
    if not rows:
        return {}
    def eng(r):
        return ((r["saves"] or 0) * 3 + (r["shares"] or 0) * 3 + (r["comments"] or 0) * 2 + (r["likes"] or 0)) / r["views"]
    overall = sum(eng(r) for r in rows) / len(rows) or 1e-9
    groups: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        groups[r["k"]].append(eng(r))
    lifts = {}
    for k, vals in groups.items():
        n = len(vals)
        raw = (sum(vals) / n) / overall
        lifts[k] = 1 + (raw - 1) * (n / (n + 5))   # shrinkage
    return {k: max(0.5, min(2.0, v)) for k, v in lifts.items()}


def recency_penalty(memory: ContentMemory, kind: str, batch_date: str) -> dict[str, float]:
    pen: dict[str, float] = defaultdict(lambda: 1.0)
    d = date.fromisoformat(batch_date)
    for r in memory.recent(kind, 7, before=batch_date):
        age = (d - date.fromisoformat(r["batch_date"])).days
        factor = 0.45 if age <= 1 else 0.7 if age <= 3 else 0.85
        pen[r["value"]] = min(pen[r["value"]], factor)
    return pen


def pick_trend_seeds(research_store, memory: ContentMemory, batch_date: str, n_slots: int,
                     families_cap: int) -> list[list[dict]]:
    """Distinct high-scoring trend clusters, avoiding clusters already used in the last 14 days."""
    if research_store is None:
        return [[] for _ in range(n_slots)]
    since = (date.fromisoformat(batch_date) - timedelta(days=8)).isoformat()
    rows = research_store.q("""SELECT id, platform, access_method, source_url, title, topic, topic_family, cluster_id,
                                      trend_score, confidence, relevance_score, hook_type, content_format, emotional_angle,
                                      main_takeaway, suggested_angles, engagement_metrics, source_metadata, community
                               FROM trends WHERE last_seen_at >= ? AND relevance_score >= 0.6
                               ORDER BY trend_score DESC LIMIT 200""", (since,))
    used_sources = set(memory.values("source", 14, before=batch_date))
    by_cluster: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["id"] in used_sources:
            continue
        by_cluster[r["cluster_id"]].append(r)
    clusters = sorted(by_cluster.values(), key=lambda items: -max(i["trend_score"] or 0 for i in items))
    seeds: list[list[dict]] = []
    fam_count: Counter = Counter()
    for items in clusters:
        fam = items[0]["topic_family"]
        if fam_count[fam] >= families_cap and fam != "misc":
            continue
        fam_count[fam] += 1
        seeds.append([_seed_view(i) for i in items[:3]])
        if len(seeds) == n_slots:
            break
    while len(seeds) < n_slots:
        seeds.append([])
    return seeds


def _seed_view(r: dict) -> dict:
    meta = r.get("source_metadata") or {}
    # Search-index titles often contain a creator's name: expose topic/takeaway instead of the raw title.
    title = r["title"] if r["platform"] == "reddit" else (r.get("topic") or r["title"])
    return {"id": r["id"], "platform": r["platform"], "access_method": r["access_method"], "url": r["source_url"],
            "title": title, "topic": r.get("topic"), "topic_family": r.get("topic_family"),
            "trend_score": r.get("trend_score"), "confidence": r.get("confidence"), "hook_type": r.get("hook_type"),
            "content_format": r.get("content_format"), "emotional_angle": r.get("emotional_angle"),
            "takeaway": r.get("main_takeaway"), "suggested_angles": r.get("suggested_angles") or [],
            "why_it_works": meta.get("why_it_works"), "metrics": r.get("engagement_metrics") or {},
            "community": r.get("community")}


def plan_batch(settings, store, research_store, batch_date: str, salt: str = "") -> list[SlotPlan]:
    rng = random.Random(f"rezenit-{batch_date}{salt}")
    memory = ContentMemory(store)
    creative = settings.creative
    creators = settings.creator_ids
    per = settings.batch["carousels_per_creator"]
    div = settings.section("diversity")
    styles = creative["design_styles"]
    own = {c: settings.creators[c].get("design_styles") for c in creators}
    illustrated = [c for c in creators if not own[c]]

    style_lift = performance_lift(store, "design_style")
    cat_lift = performance_lift(store, "category")
    hook_lift = performance_lift(store, "hook_style")
    style_pen = recency_penalty(memory, "style", batch_date)
    cat_pen = recency_penalty(memory, "category", batch_date)

    # 1) Styles: 5 distinct per creator, then repair so all styles appear in the day.
    creator_styles: dict[str, list[str]] = {}
    for c in creators:
        weights = {s: settings.creators[c]["style_weights"].get(s, 1) * style_lift.get(s, 1) * style_pen[s]
                   for s in (own[c] or styles)}
        chosen = []
        pool = dict(weights)
        for _ in range(per):
            pick = _weighted_choice(rng, pool)
            chosen.append(pick)
            pool.pop(pick)
        creator_styles[c] = chosen
    if div.get("require_all_styles_daily", True) and len(illustrated) * per >= len(styles):
        for _ in range(20):
            counts = Counter(s for c in illustrated for s in creator_styles[c])
            missing = [s for s in styles if counts[s] == 0]
            if not missing:
                break
            m = missing[0]
            # Give it to the creator who likes it most, replacing one of their styles used by others too.
            best = max(illustrated, key=lambda c: settings.creators[c]["style_weights"].get(m, 1))
            for c in sorted(illustrated, key=lambda c: -settings.creators[c]["style_weights"].get(m, 1)):
                dup = [s for s in creator_styles[c] if counts[s] > 1]
                if dup:
                    weakest = min(dup, key=lambda s: settings.creators[c]["style_weights"].get(s, 1))
                    creator_styles[c][creator_styles[c].index(weakest)] = m
                    break
            else:
                creator_styles[best][-1] = m
    for c in creators:
        rng.shuffle(creator_styles[c])

    # 2) Seeds from research.
    n = len(creators) * per
    seeds = pick_trend_seeds(research_store, memory, batch_date, n, div.get("max_topic_family_per_day", 2))
    rng.shuffle(seeds)

    # 3) Slide counts.
    mix = settings.batch.get("slide_count_mix", [5, 6, 7])
    counts_pool = [mix[i % len(mix)] for i in range(n)]
    rng.shuffle(counts_pool)

    # 4) Features.
    features = list(settings.brand["features"].keys())
    feat_pen = recency_penalty(memory, "feature", batch_date)
    feature_pool = []
    while len(feature_pool) < n:
        batch = sorted(features, key=lambda f: -feat_pen[f] * rng.random())
        feature_pool.extend(batch)
    feature_pool = feature_pool[:n]
    rng.shuffle(feature_pool)

    # 5) CTA wording.
    sec = creative["secondary_ctas"]
    used_ctas = set(memory.values("cta", 3, before=batch_date))
    cta_types = ["save", "share"] * (n // 2 + 1)
    rng.shuffle(cta_types)
    cta_texts = {t: [x for x in sec[t] if x not in used_ctas] or list(sec[t]) for t in sec}
    for t in cta_texts:
        rng.shuffle(cta_texts[t])

    used_categories: set[str] = set()
    hook_count: Counter = Counter()
    formats = creative.get("hook_formats") or {}
    fmt_pen = recency_penalty(memory, "hook_format", batch_date)
    fmt_count: Counter = Counter()
    family_count: Counter = Counter()
    plans: list[SlotPlan] = []
    # Text-first creators choose categories first (they have exclusions); illustrated ones then take
    # style-compatible categories from what is left. Slot index i still follows the configured order.
    order = sorted(creators, key=lambda c: 0 if own[c] else 1)
    for c in order:
        i = creators.index(c) * per
        creator_hooks: set[str] = set()
        creator_formats: set[str] = set()
        bias = set(settings.creators[c].get("category_bias", []))
        for seq in range(1, per + 1):
            style = creator_styles[c][seq - 1]
            excluded = set(settings.creators[c].get("exclude_categories", []))
            cats = {k: v["prior"] * (1.5 if k in bias else 1) * cat_lift.get(k, 1) * cat_pen[k]
                    for k, v in creative["categories"].items()
                    if (own[c] or style in v["styles"]) and k not in used_categories and k not in excluded}
            if not cats:  # all compatible categories used — relax compatibility, keep uniqueness
                cats = {k: v["prior"] for k, v in creative["categories"].items() if k not in used_categories}
            category = _weighted_choice(rng, cats)
            used_categories.add(category)

            hooks = {h: (1.6 if h == "number-list" else 1.0) * hook_lift.get(h, 1)
                     for h in creative["hook_styles"]
                     if h not in creator_hooks and hook_count[h] < div.get("max_hook_style_per_day", 2)}
            hook = _weighted_choice(rng, hooks)
            creator_hooks.add(hook)
            hook_count[hook] += 1

            hook_format = ""
            if formats:
                fopts = {f: v.get("lift", 1.0) * fmt_pen[f] for f, v in formats.items()
                         if f not in creator_formats and fmt_count[f] < div.get("max_hook_format_per_day", 2)}
                hook_format = _weighted_choice(rng, fopts or {f: 1.0 for f in formats if f not in creator_formats})
                creator_formats.add(hook_format)
                fmt_count[hook_format] += 1

            seed = seeds[i]
            fam = seed[0]["topic_family"] if seed else "open"
            if fam != "open" and family_count[fam] >= div.get("max_topic_family_per_day", 2):
                fam = "open"
            family_count[fam] += 1

            ctype = cta_types[i]
            hint = cta_texts[ctype].pop() if cta_texts[ctype] else rng.choice(sec[ctype])
            plans.append(SlotPlan(c, seq, style, category, hook, counts_pool[i], ctype, hint,
                                  feature_pool[i], fam, seed, hook_format))
            i += 1
    plans.sort(key=lambda p: (creators.index(p.creator), p.sequence_number))
    return plans
