"""Content pipeline for one creator's slots: write → QC → review → rewrite → reserve fallback."""
from __future__ import annotations

from collections import Counter

import yaml

from ..config import CONFIG_DIR
from ..llm import LLMClient, LLMBudgetExceeded, LLMError
from ..util.log import get_logger
from . import fact_checker, quality
from .memory import ContentMemory
from .originality import day_conflicts, originality_score
from .writer import write_carousels

log = get_logger("content")


def load_reserve() -> list[dict]:
    with open(CONFIG_DIR / "reserve.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)["carousels"]


def reserve_carousel(settings, memory: ContentMemory, plan: dict, batch_id: str, batch_date: str,
                     used_keys: set[str], exclude_topics: set[str], allow_repeat: bool = True) -> dict | None:
    """Pick a pre-written reserve carousel for this slot: first one unused in 60 days, else (allow_repeat)
    the least-recently-used one not already used today. Returns a normalized, QC-passed carousel or None."""
    last_used: dict[str, str] = {}
    for r in memory.recent("topic", 3650, before=batch_date):
        last_used.setdefault(r["value"], r["batch_date"])
    creator = plan["creator"]
    # Creator-specific reserve carousels (text-first formats) come first; shared ones are open to everyone.
    lib = [r for r in load_reserve() if r["key"] not in used_keys and r["topic"] not in exclude_topics
           and (not r.get("creators") or creator in r["creators"])]
    lib.sort(key=lambda r: 0 if r.get("creators") else 1)
    fresh = [r for r in lib if r["topic"] not in last_used or last_used[r["topic"]] < _days_before(batch_date, 60)]
    ordered = fresh + (sorted([r for r in lib if r not in fresh],
                              key=lambda r: (last_used.get(r["topic"], ""), 0 if r.get("creators") else 1))
                       if allow_repeat else [])
    for r in ordered:
        raw = {k: v for k, v in r.items() if k not in ("key", "category", "creators")}
        raw["slot"] = plan["sequence_number"]
        raw["inspiration_mode"] = "evergreen"
        rplan = dict(plan, slide_count=len(raw["slides"]), category=r["category"])
        car = quality.normalize(raw, rplan, settings, batch_id, batch_date)
        issues = quality.check(car, rplan, settings)   # memory check skipped: repeats are deliberate here
        if quality.blocking(issues):
            log.error("reserve %s failed QC: %s", r["key"], quality.blocking(issues))
            continue
        used_keys.add(r["key"])
        repeat = r not in fresh
        note = (f"used reserve carousel {r['key']} (REPEAT — last used {last_used.get(r['topic'])})" if repeat
                else f"used reserve carousel {r['key']}")
        car["qc_report"] = {"issues": issues + [{"severity": "warn", "code": "reserve_repeat" if repeat else "reserve_used",
                                                  "slide": None, "msg": note}]}
        car.update(source_kind="reserve", status="written", category=r["category"], reserve_key=r["key"])
        return car
    return None


def _days_before(day: str, n: int) -> str:
    from datetime import date, timedelta
    return (date.fromisoformat(day) - timedelta(days=n)).isoformat()


def trend_texts(plans: list[dict]) -> list[str]:
    return [f"{s.get('title', '')}" for p in plans for s in p.get("trend_seeds", [])]


def _draft_summary(car: dict, attempt: int, model: str | None, blocks: list[str]) -> dict:
    return {"attempt": attempt, "model": model, "problems": blocks[:8], "topic": car.get("topic"),
            "secondary_cta": car.get("secondary_cta"),
            "slides": [{"headline": s.get("headline"), "body": s.get("body"), "bullets": s.get("bullets")}
                       for s in car["content"]["slides"] if s["role"] != "cta"]}


def produce(settings, llm: LLMClient, memory: ContentMemory, creator: str, plans: list[dict], batch_id: str,
            batch_date: str, taken_today: list[str], reserve_used: set[str],
            initial_feedback: dict[int, list[str]] | None = None, allow_reserve: bool = True) -> dict[int, dict]:
    """Fallback ladder per slot:
      1. the creator's slots written together (max_write_attempts rounds, with feedback)
      2. each still-failing slot rewritten on its own (single_slot_attempts rounds)
      3. a reserve carousel unused in 60 days, then 4. the least-recently-used reserve carousel
    Rejected drafts are kept in qc_report["rejected_drafts"]. With allow_reserve=False (diversity rewrites)
    steps 3–4 are skipped and the caller keeps its original carousel."""
    pending = {p["sequence_number"]: p for p in plans}
    done: dict[int, dict] = {}
    feedback: dict[int, list[str]] = dict(initial_feedback or {})
    last_errors: dict[int, list[str]] = {}
    drafts: dict[int, list[dict]] = {}
    sources = trend_texts(plans)
    budget_gone = False

    def run_round(slot_plans: list[dict], attempt: int) -> None:
        nonlocal budget_gone
        try:
            raws = write_carousels(llm, settings, creator, slot_plans, memory, batch_date, feedback or None,
                                   taken_today + [c["topic"] for c in done.values()])
        except LLMBudgetExceeded as exc:
            log.error("LLM budget exhausted: %s", exc)
            budget_gone = True
            return
        except LLMError as exc:
            log.warning("%s attempt %d: writer failed: %s", creator, attempt, exc)
            for p in slot_plans:
                last_errors[p["sequence_number"]] = [f"writer error: {exc}"]
            return
        candidates = {}
        for plan in slot_plans:
            seq = plan["sequence_number"]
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
                drafts.setdefault(seq, []).append(_draft_summary(car, attempt, llm.model_used, blocks))
                log.info("%s #%d attempt %d rejected: %s", creator, seq, attempt, "; ".join(blocks)[:300])
                continue
            car.update(source_kind="llm", status="written")
            done[seq] = car
            pending.pop(seq)

    attempt = 0
    if llm.available():
        for _ in range(settings.batch.get("max_write_attempts", 3)):           # step 1: together
            if not pending or budget_gone:
                break
            attempt += 1
            run_round(list(pending.values()), attempt)
        for _ in range(settings.batch.get("single_slot_attempts", 2)):         # step 2: one at a time
            for seq in list(pending):
                if budget_gone or seq not in pending:
                    continue
                run_round([pending[seq]], attempt + 1)
            attempt += 1

    if allow_reserve and settings.batch.get("allow_reserve_fallback", True):    # steps 3–4
        for seq, plan in list(pending.items()):
            car = reserve_carousel(settings, memory, plan, batch_id, batch_date, reserve_used,
                                   set(taken_today) | {c["topic"] for c in done.values()})
            if car is None:
                continue
            car["qc_report"]["previous_errors"] = last_errors.get(seq, [])
            done[seq] = car
            pending.pop(seq)

    for seq in pending:
        done[seq] = {"status": "failed", "last_error": "; ".join(last_errors.get(seq, ["unknown"]))[:1000],
                     "sequence_number": seq}
    for seq, car in done.items():
        if drafts.get(seq):
            car.setdefault("qc_report", {})["rejected_drafts"] = drafts[seq][-4:]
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
