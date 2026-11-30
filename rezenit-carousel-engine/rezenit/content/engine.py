"""Content pipeline for one creator's slots: write → QC → review → rewrite → reserve fallback."""
from __future__ import annotations

from collections import Counter

import yaml

from ..config import CONFIG_DIR
from ..llm import GeminiClient, LLMBudgetExceeded, LLMError
from ..util.log import get_logger
from . import fact_checker, quality
from .memory import ContentMemory
from .originality import day_conflicts, originality_score
from .writer import write_carousels

log = get_logger("content")


def load_reserve() -> list[dict]:
    with open(CONFIG_DIR / "reserve.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)["carousels"]


def reserve_for(plan: dict, memory: ContentMemory, batch_date: str, used_keys: set[str]) -> dict | None:
    recent = set(memory.values("topic", 60, before=batch_date))
    for r in load_reserve():
        if r["key"] in used_keys or r["topic"] in recent:
            continue
        used_keys.add(r["key"])
        raw = {k: v for k, v in r.items() if k not in ("key", "category")}
        raw["slot"] = plan["sequence_number"]
        raw["inspiration_mode"] = "evergreen"
        return raw | {"_reserve_key": r["key"], "_category": r["category"]}
    return None


def trend_texts(plans: list[dict]) -> list[str]:
    return [f"{s.get('title', '')}" for p in plans for s in p.get("trend_seeds", [])]


def produce(settings, llm: GeminiClient, memory: ContentMemory, creator: str, plans: list[dict], batch_id: str,
            batch_date: str, taken_today: list[str], reserve_used: set[str],
            initial_feedback: dict[int, list[str]] | None = None) -> dict[int, dict]:
    """Returns {sequence_number: carousel dict with qc_report}. Carousels that fail everything are returned with
    status 'failed' so the batch can report them honestly."""
    max_attempts = settings.batch.get("max_write_attempts", 3)
    pending = {p["sequence_number"]: p for p in plans}
    done: dict[int, dict] = {}
    feedback: dict[int, list[str]] = dict(initial_feedback or {})
    last_errors: dict[int, list[str]] = {}
    sources = trend_texts(plans)

    for attempt in range(1, max_attempts + 1):
        if not pending:
            break
        if not llm.available():
            break
        try:
            raws = write_carousels(llm, settings, creator, list(pending.values()), memory, batch_date,
                                   feedback or None, taken_today + [c["topic"] for c in done.values()])
        except LLMBudgetExceeded as exc:
            log.error("LLM budget exhausted: %s", exc)
            break
        except LLMError as exc:
            log.warning("%s attempt %d: writer failed: %s", creator, attempt, exc)
            for seq in pending:
                last_errors[seq] = [f"writer error: {exc}"]
            continue
        candidates = {}
        for seq, plan in pending.items():
            raw = raws.get(seq)
            if raw is None:
                last_errors[seq] = ["writer returned nothing for this slot"]
                feedback[seq] = ["You did not return this slot last time. Return it."]
                continue
            car = quality.normalize(raw, plan, settings, batch_id, batch_date)
            issues = quality.check(car, plan, settings, memory, sources)
            if not quality.blocking(issues):
                issues += quality.grammar_check(car, settings)
            car["qc_report"] = {"issues": issues, "attempt": attempt, "model": llm.model_used}
            car["attempts"] = attempt
            candidates[seq] = car
        # LLM editor review for the ones that passed deterministic checks.
        clean = [c for c in candidates.values() if not quality.blocking(c["qc_report"]["issues"])]
        if clean:
            reviews = fact_checker.review(llm, settings, clean)
            for c in clean:
                c["qc_report"]["issues"] += reviews.get(c["id"], [])
        for seq, car in candidates.items():
            blocks = quality.blocking(car["qc_report"]["issues"])
            if blocks:
                feedback[seq] = blocks[:8]
                last_errors[seq] = blocks
                log.info("%s #%d attempt %d rejected: %s", creator, seq, attempt, "; ".join(blocks)[:300])
                continue
            car["source_kind"] = "llm"
            car["status"] = "written"
            done[seq] = car
            pending.pop(seq)

    # Reserve fallback for anything still pending.
    for seq, plan in list(pending.items()):
        if not settings.batch.get("allow_reserve_fallback", True):
            break
        raw = reserve_for(plan, memory, batch_date, reserve_used)
        if raw is None:
            continue
        plan = dict(plan, slide_count=len(raw["slides"]) + 1, category=raw.pop("_category"))
        key = raw.pop("_reserve_key")
        car = quality.normalize(raw, plan, settings, batch_id, batch_date)
        issues = quality.check(car, plan, settings, memory)
        if quality.blocking(issues):
            log.error("reserve %s failed QC: %s", key, quality.blocking(issues))
            continue
        car["qc_report"] = {"issues": issues + [{"severity": "warn", "code": "reserve_used", "slide": None,
                                                  "msg": f"LLM unavailable/failed; used reserve carousel {key}"}],
                            "previous_errors": last_errors.get(seq, [])}
        car["source_kind"] = "reserve"
        car["status"] = "written"
        car["category"] = plan["category"]
        car["slide_count_plan"] = plan["slide_count"]
        done[seq] = car
        pending.pop(seq)

    for seq, plan in pending.items():
        done[seq] = {"status": "failed", "last_error": "; ".join(last_errors.get(seq, ["unknown"]))[:1000],
                     "sequence_number": seq}
    for car in done.values():
        if car.get("status") == "written":
            car["originality"] = originality_score(" ".join(quality.slide_text(s) for s in car["content"]["slides"]),
                                                   sources, memory.values("hook", 60, before=batch_date))
    return done


def day_level_problems(settings, carousels: list[dict]) -> dict[str, list[str]]:
    """Diversity rules across the whole day. Returns {carousel_id: [problems]} for ones to rewrite."""
    div = settings.section("diversity")
    problems: dict[str, list[str]] = {}
    for a, b, s in day_conflicts(carousels, 0.5):
        problems.setdefault(b, []).append(f"too similar to another carousel today ({s}); choose a different topic and hook")
    feats = Counter(c["feature"] for c in carousels)
    for f, n in feats.items():
        if n > div.get("max_feature_per_day", 2):
            for c in [c for c in carousels if c["feature"] == f][div.get("max_feature_per_day", 2):]:
                problems.setdefault(c["id"], []).append(f"feature '{f}' is already promoted {n} times today; pick another fitting feature")
    fams = Counter(c["topic_family"] for c in carousels if c["topic_family"] != "misc")
    for fam, n in fams.items():
        cap = div.get("max_topic_family_per_day", 2) + 1   # one over the planning cap is tolerated
        if n > cap:
            for c in [c for c in carousels if c["topic_family"] == fam][cap:]:
                problems.setdefault(c["id"], []).append(f"too many carousels about '{fam}' today; choose a different theme")
    return problems
