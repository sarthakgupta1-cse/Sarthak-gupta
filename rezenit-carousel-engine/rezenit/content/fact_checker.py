"""Second-opinion review by the LLM: claims vs the evidence bank, tone, safety, coherence.

The deterministic checks in quality.py are the hard gate; this reviewer catches what
regexes can't (a claim stretched beyond its source, a slide that doesn't follow from
the previous one, a hook that over-promises, an implied real testimonial).
"""
from __future__ import annotations

import json

from ..llm import LLMClient, LLMError
from ..util.log import get_logger
from ..util.text import censor
from .quality import slide_text

log = get_logger("fact_check")

SYSTEM = """You are a strict editor and fact-checker for a shame-free p*rn-recovery brand.
For each carousel, compare every factual statement with the cited evidence entries (claim + caveat). Flag:
- claim_overreach: a statement goes beyond its cited source, drops an important caveat (e.g. correlational stated as
  causal; smoking/general research presented as p*rn research), or states a fact without a citation
- unsupported_number: a statistic not in the source's numbers, or an invented duration/quantity stated as fact
  (e.g. "the high lasts sixteen hours", "most relapses happen at night") — advice like "wait 10 minutes" is fine
- shaming: language that shames people or frames addiction as a moral failure
- medical: medical advice, cure promises, or implying the app replaces treatment
- promotion: the brand sentence ("brand_mention") must be a quiet, passing mention — no selling, urgency, "download",
  "try", "get", store names or links, and any feature it names must match "verified_features"
- fake_story: a fictional scenario presented as a real person's story, or an invented testimonial/quote
- incoherent: slides that don't follow logically, filler, or a hook the carousel doesn't deliver on
- explicit: sexual imagery/graphic description
- grammar: clear grammar or spelling errors
Severity "block" for anything that is inaccurate, unsafe or misleading; "warn" for style suggestions.
Return {"reviews": [{"id": "<carousel id>", "issues": [{"severity": "block|warn", "type": "...", "slide": <n|null>,
"detail": "<what is wrong and how to fix it, <= 30 words>"}]}]}. Return an empty issues list when a carousel is fine.
Be precise: do not flag accurate, well-hedged statements."""


def review(llm: LLMClient, settings, carousels: list[dict]) -> dict[str, list[dict]]:
    ev = settings.evidence_by_id()
    payload = []
    for c in carousels:
        slides = [{"n": s["index"], "text": slide_text(s), "citations": s.get("citations", [])}
                  for s in c["content"]["slides"] if s["role"] != "cta"]
        cited = sorted({x for s in slides for x in s["citations"] if x in ev})
        payload.append({"id": c["id"], "slides": slides, "brand_mention": c.get("primary_cta", ""),
                        "verified_features": {k: v["site_text"] for k, v in settings.brand["features"].items()},
                        "evidence": {i: {"claim": censor(ev[i]["claim"]), "caveat": censor(ev[i].get("caveat", "")),
                                         "numbers": ev[i].get("numbers", []), "level": ev[i]["level"]} for i in cited}})
    try:
        data = llm.complete_json(SYSTEM, json.dumps(payload, ensure_ascii=False),
                                 temperature=settings.section("llm").get("review_temperature", 0.2), max_tokens=12000,
                                 task="review")
    except LLMError as exc:
        log.warning("LLM review unavailable: %s", exc)
        return {c["id"]: [{"severity": "warn", "code": "review_unavailable", "slide": None,
                           "msg": f"LLM fact-check unavailable: {exc}"}] for c in carousels}
    out: dict[str, list[dict]] = {c["id"]: [] for c in carousels}
    for r in data.get("reviews", []) if isinstance(data, dict) else []:
        if r.get("id") not in out:
            continue
        for i in r.get("issues", []) or []:
            sev = "block" if i.get("severity") == "block" else "warn"
            out[r["id"]].append({"severity": sev, "code": f"review_{i.get('type', 'other')}", "slide": i.get("slide"),
                                 "msg": str(i.get("detail", ""))[:240]})
    return out
