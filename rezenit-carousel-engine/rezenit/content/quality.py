"""Normalisation and deterministic text quality control for a carousel.

Issues are {"severity": "block"|"warn", "code", "slide", "msg"}. Any block issue
sends the carousel back to the writer with the messages as feedback.
"""
from __future__ import annotations

import re
from typing import Any

from ..util.http import request
from ..util.log import get_logger
from ..util.text import (censor, english_ratio, extract_numbers, flesch_reading_ease, normalize_number, sentences,
                         similarity, slugify, strip_markup)
from ..research.clustering import topic_family

log = get_logger("quality")

# Promotion is deliberately subtle (TikTok is strict about app promotion): no download/store/link wording anywhere,
# and the brand name appears exactly once per carousel, inside an ordinary sentence.
PROMO_RE = re.compile(r"\bdownload|app\s*store|google\s*play|play\s*store|\bour app\b|link in (?:my |the )?bio|\bin-app\b|"
                      r"\binstall\b|\bapp link\b|promo code|use code", re.I)
BRAND_RE = re.compile(r"rezen\s*it", re.I)
SALES_VERBS_RE = re.compile(r"\b(download|install|try|get|grab|check out|sign up|join|subscribe|use code)\b", re.I)
CLAIM_WORDS_RE = re.compile(r"\b(stud(y|ies)|research(ers)?|scientists?|scholars?|historians?|experts?|psychologists?|"
                            r"neuroscientists?|doctors say|data shows?|evidence (shows|suggests)|survey|meta-analysis|trial|"
                            r"experiment(s)? (show|found)|found that|according to)\b|%|\bpercent\b", re.I)
# Brain/dopamine words count as a factual claim only next to mechanism language
# ("dopamine spikes", "rewires your brain", "brain activity") — not figures of speech ("your brain on autopilot").
BRAIN_WORD_RE = re.compile(r"\b(brain|dopamine|neuro\w*|amygdala|prefrontal|cortex|receptors?|neurons?)\b", re.I)
BRAIN_MECHANISM_RE = re.compile(
    r"\b(release[sd]?|rewir\w*|wired|spikes?|flood\w*|desensiti\w*|shrink\w*|chemi\w*|circuit\w*|activity|regions?|"
    r"scans?|imaging|lights? up|receptors?|pathways?|grey matter|gray matter|hormones?|levels?|baseline|reward system|"
    r"physically|literally changes?|changes? (your|the) brain|heal\w*)\b", re.I)
# Numbers that are labels, not quantities: "Day 14", "Week 3", "Step 2", "#4", "No. 5".
LABEL_NUM_RE = r"(day|week|month|year|step|phase|stage|rule|no\.|#|chapter|part|level|round|trigger|tip|sign)\s*$"
SAFE_SHAME_CONTEXT_RE = re.compile(r"\b(feel|feels|felt|feeling|like|call(ed)? (you|yourself|myself)|told (you|yourself))\b"
                                   r"[^.!?]{0,30}$", re.I)
BANNED_CLAIMS = [
    (r"dopamine (detox|reset|fast)", "unsupported 'dopamine detox/reset' framing"),
    (r"fried (your |his |her )?brain|brain damage|damag\w* (your |the )?brain|shrinks? (your |the )?brain", "brain-damage claim"),
    (r"permanent(ly)? (damage|change|rewire)", "permanence claim"),
    (r"rewire (your |the )?brain in \d+", "time-boxed rewiring claim"),
    (r"\bcur(e|es|ed|ing) (your |the |p\*rn |addiction|compulsive)|guaranteed? (recovery|results|to (quit|recover|heal))",
     "cure/guarantee promise"),
    (r"(causes?|caused) (erectile|ed\b|impotence|depression|anxiety)", "causal medical claim"),
    (r"(will|always|inevitably) (destroy|ruin)s? (your |every )?relationship", "inevitable-harm claim"),
    (r"replace(s)? (therapy|a therapist|treatment|your doctor)", "replaces-treatment claim"),
]
SHAME_RE = re.compile(r"\b(disgusting|pathetic|loser|worthless|degenerate|pervert|weak man|you're broken|you are broken|"
                      r"subhuman|filthy|sick person|freak)\b", re.I)
GENERIC_HOOK_RE = re.compile(r"^(\d+ )?(ways|tips) to (quit|stop) p\*rn\.?$|^how to (become|be) disciplined|"
                             r"^you need to stop watching p\*rn", re.I)
TIME_UNIT_RE = r"\s*(-\s*)?(minutes?|mins?|seconds?|secs?|hours?|hrs?|days?|weeks?|months?|years?|am|pm|a\.m\.|p\.m\.|nights?)\b"
_WORD_NUMS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                          "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_WORD_NUMS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                   "hundred": 100, "thousand": 1000, "million": 10**6, "billion": 10**9})
WORD_NUM_RE = re.compile(r"\b(" + "|".join(sorted(_WORD_NUMS, key=len, reverse=True)) + r")(?:[- ](one|two|three|four|five|"
                         r"six|seven|eight|nine))?\s+(percent|per cent|times (?:more|less|higher|lower|as)|"
                         r"(?:hours?|days?|minutes?|weeks?|months?|years?)\b|out of)", re.I)

def _walk_text(obj: Any, fn):
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, list):
        return [_walk_text(x, fn) for x in obj]
    if isinstance(obj, dict):
        return {k: (_walk_text(v, fn) if k not in ("type", "who", "expression", "scene", "name", "role", "citations")
                    else v) for k, v in obj.items()}
    return obj


def slide_text(slide: dict) -> str:
    parts = [slide.get("kicker", ""), slide.get("headline", ""), slide.get("body", ""), *slide.get("bullets", [])]
    v = slide.get("visual") or {}
    for key in ("label", "text", "top", "bottom", "cue", "routine", "reward", "start", "peak", "end", "left_title",
                "right_title"):
        if isinstance(v.get(key), str):
            parts.append(v[key])
    for key in ("items", "left", "right", "nodes"):
        parts.extend(x for x in v.get(key, []) if isinstance(x, str))
    for st in v.get("steps", []) or []:
        parts.extend([str(st.get("label", "")), str(st.get("text", ""))] if isinstance(st, dict) else [str(st)])
    for m in v.get("messages", []) or []:
        parts.append(str(m.get("text", "")) if isinstance(m, dict) else str(m))
    for p in v.get("panels", []) or []:
        parts.append(str(p.get("bubble", "")) if isinstance(p, dict) else str(p))
    for b in v.get("bars", []) or []:
        if isinstance(b, dict):
            parts.append(f"{b.get('label', '')} {b.get('value', '')}{v.get('unit', '')}")
    if v.get("type") == "big_number":
        parts.append(str(v.get("value", "")))
    if v.get("type") == "donut":
        parts.append(f"{v.get('percent', '')}%")
    seen, unique = set(), []
    for p in parts:   # the same checklist item can appear in both bullets and visual.items
        key = str(p).strip().lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(str(p))
    return "\n".join(unique)


def normalize(raw: dict, plan: dict, settings, batch_id: str, batch_date: str) -> dict:
    """Canonical carousel dict (DB row shape) from the writer's raw JSON."""
    raw = _walk_text(raw, lambda s: censor(re.sub(r"[ \t]+", " ", s).strip())) if settings.section("copy").get("censor_word", True) else raw
    creator, seq = plan["creator"], plan["sequence_number"]
    cid = f"{batch_date}-{creator}-{seq:02d}"
    ev = settings.evidence_by_id()
    slides = []
    for i, s in enumerate(raw.get("slides") or [], 1):
        visual = s.get("visual") if isinstance(s.get("visual"), dict) else {"type": "none"}
        visual.setdefault("type", "none")
        slides.append({
            "index": i, "role": "hook" if i == 1 else "value", "kicker": str(s.get("kicker") or "")[:40],
            "headline": str(s.get("headline") or ""), "body": str(s.get("body") or ""),
            "bullets": [str(b) for b in (s.get("bullets") or []) if str(b).strip()][:6],
            "visual": visual,
            "mood": str(s.get("mood") or "").strip().lower()[:20],
            # Only evidence-bank ids count as citations (the model sometimes lists research-trend ids here).
            "citations": [c for c in (s.get("citations") or []) if isinstance(c, str) and re.fullmatch(r"[EP]\d{2}", c)],
        })
    feature = raw.get("feature") if raw.get("feature") in settings.brand["features"] else None
    secondary = str(raw.get("secondary_cta") or plan["secondary_cta_hint"]).strip()
    if slides:
        slides[-1]["cta_note"] = secondary
    for s in slides:
        s["sources_line"] = " · ".join(ev[c]["short"] for c in s["citations"] if c in ev and ev[c]["level"] != "practice")
        s["total"] = len(slides)
    inserted = None
    if slides and not sum(len(BRAND_RE.findall(strip_markup(slide_text(x)))) for x in slides):
        # The writer forgot the single brand mention (the most common rejection): add one quiet, verified
        # sentence instead of spending another Gemini request on a rewrite.
        key = feature or plan.get("preferred_feature") or "journal"
        inserted = insert_brand_mention(slides, key if key in BRAND_SENTENCES else "journal")
        if inserted:
            feature = feature or (key if key in settings.brand["features"] else None)
    brand_mention = ""
    for s in slides:
        for sent in re.split(r"(?<=[.!?])\s+|\n+", strip_markup(slide_text(s))):
            if BRAND_RE.search(sent):
                brand_mention = sent.strip()
                s["brand_mention"] = True
                break
        if brand_mention:
            break
    all_slides = slides
    hook = strip_markup(slides[0]["headline"]) if slides else ""
    topic = str(raw.get("topic") or hook)[:120]
    used_ids = sorted({c for s in slides for c in s["citations"] if c in ev})
    fam, _ = topic_family(f"{topic} {hook}", settings.creative["topic_families"])
    seeds = {t["id"]: t for t in plan.get("trend_seeds", [])}
    inspired = [i for i in (raw.get("inspired_by") or []) if i in seeds]
    hashtags = []
    for t in raw.get("hashtags") or []:
        t = "#" + re.sub(r"[^a-z0-9_]", "", str(t).lower().replace("porn", "p0rn"))
        if len(t) > 2 and t not in hashtags and "rezen" not in t:   # no brand hashtag (subtle promotion)
            hashtags.append(t)
    links = settings.brand["links"]
    return {
        "id": cid, "batch_id": batch_id, "batch_date": batch_date, "creator": creator, "sequence_number": seq,
        "topic": topic, "topic_slug": slugify(topic), "hook": hook, "category": plan["category"],
        "design_style": plan["design_style"], "hook_style": plan["hook_style"], "topic_family": fam,
        "feature": feature, "primary_cta": brand_mention, "secondary_cta": secondary,
        "secondary_cta_type": plan["secondary_cta_type"], "slide_count": len(all_slides),
        "content": {"concept": raw.get("concept", ""), "metaphor": raw.get("metaphor", ""),
                    "visual_concept": raw.get("visual_concept", ""), "inspiration_mode": raw.get("inspiration_mode", "evergreen"),
                    "inspired_by": inspired, "slides": all_slides, "brand_mention": brand_mention,
                    "brand_mention_added": bool(inserted), "hook_format": plan.get("hook_format", "")},
        "caption": _caption_with_sources(str(raw.get("caption") or "").strip(), [ev[i] for i in used_ids], settings),
        "hashtags": hashtags[:10],
        "research_sources": [{"id": i, "short": ev[i]["short"], "citation": ev[i]["citation"], "url": ev[i].get("url", ""),
                              "level": ev[i]["level"]} for i in used_ids],
        "trend_refs": [{"id": i, "url": seeds[i]["url"], "platform": seeds[i]["platform"],
                        "access_method": seeds[i]["access_method"], "title": seeds[i]["title"]} for i in inspired],
        "links": {"app_store": links["app_store"], "google_play": links["google_play"]},
    }


def _caption_with_sources(caption: str, sources: list[dict], settings) -> str:
    """Story carousels carry no source line on the slides, so the sources go at the end of the caption."""
    sources = [e for e in sources if e.get("level") != "practice"]   # practice tips are not research sources
    if not sources or not (getattr(settings, "story", None) or {}).get("enabled") or "Sources:" in caption:
        return caption
    return f"{caption}\n\nSources: " + "; ".join(e["short"] for e in sources)


# One quiet sentence per verified feature (wording follows config/brand.yaml), used when a draft has no mention.
BRAND_SENTENCES = {
    "blocker": "Some people add a device-wide blocker, like the one in RezenIt, so an urge has to wait.",
    "cooldown": "A 30-minute cooldown, like the one in RezenIt, gives an urge time to pass.",
    "accountability": "An accountability partner, like the ones matched on RezenIt, can make this lighter.",
    "combined_streak": "Some people share a streak with a partner, the way RezenIt does.",
    "panic_button": "Some people keep a panic button for that moment, like the one in RezenIt.",
    "ai_coach": "Talking it through helps, with a friend or an AI coach like RezenIt's Rizz.",
    "journal": "A private journal, like the one in RezenIt, helps you spot your patterns.",
    "audio_program": "A guided audio program, like the one in RezenIt, can take it one step at a time.",
    "daily_guides": "Short daily guides, like the ones in RezenIt, keep the next step clear.",
    "community": "An anonymous community, like the one on RezenIt, is a reminder you're not alone.",
    "discreet": "Recovery can stay private too; RezenIt uses discreet icons and widgets.",
}


def insert_brand_mention(slides: list[dict], feature: str) -> str | None:
    """Add the brand sentence to the last value slide that has room (as a chat reply on chat slides)."""
    sentence = BRAND_SENTENCES[feature]
    for s in reversed(slides[1:]):
        v = s.get("visual") or {}
        if v.get("type") == "chat" and isinstance(v.get("messages"), list):
            if len(v["messages"]) < 4 and len(strip_markup(slide_text(s)).split()) + len(sentence.split()) <= 60:
                v["messages"].append({"from": "me", "text": sentence})
                return sentence
            continue
        body = s.get("body") or ""
        if len(body) + len(sentence) + 1 <= 250 and len(strip_markup(slide_text(s)).split()) + len(sentence.split()) <= 60:
            s["body"] = f"{body} {sentence}".strip()
            return sentence
    return None


def check(car: dict, plan: dict, settings, memory=None, trend_texts: list[str] | None = None) -> list[dict]:
    issues: list[dict] = []

    def add(sev, code, msg, slide=None):
        issues.append({"severity": sev, "code": code, "slide": slide, "msg": msg})

    ev = settings.evidence_by_id()
    slides = car["content"]["slides"]
    fmt = (settings.creative.get("hook_formats") or {}).get(plan.get("hook_format") or "")
    if fmt and slides and fmt.get("pattern"):
        first = strip_markup(str(slides[0].get("headline", "")))
        if not re.search(fmt["pattern"], first, re.I):
            add("warn", "hook_format", f"slide 1 does not follow the '{plan['hook_format']}' format ({fmt['template']})", 1)
    value = slides
    bmin, bmax = settings.batch["min_slides"], settings.batch["max_slides"]

    # Structure
    if not (bmin <= len(slides) <= bmax):
        add("block", "slide_count", f"carousel has {len(slides)} slides; must be {bmin}-{bmax}")
    if len(slides) != plan["slide_count"]:
        add("block", "slide_count_plan", f"expected exactly {plan['slide_count']} slides, got {len(slides)}")
    if car.get("feature") and car["feature"] not in settings.brand["features"]:
        add("block", "feature", "unknown feature")

    # Subtle promotion: the brand appears exactly once, in a plain sentence, with no sales wording.
    brand = settings.brand["name"]
    mentions = sum(len(BRAND_RE.findall(strip_markup(slide_text(s)))) for s in slides)
    if mentions != 1:
        add("block", "brand_mentions", f"mention {brand} exactly once in the whole carousel (found {mentions})")
    mention = car.get("primary_cta") or ""
    if mention:
        if SALES_VERBS_RE.search(mention):
            add("block", "brand_sales_wording", f"the {brand} sentence must not sell ('{SALES_VERBS_RE.search(mention).group(0)}'); "
                                                f"mention it in passing, e.g. as one of several tools")
        if re.search(r"\btherap(y|ist)\b", mention, re.I):
            add("block", "brand_claim", f"don't imply {brand} is therapy (the site calls it an AI coach)")
        if re.search(r"\b(cure|guarantee|proven|clinically|best app|#1|number one)\b", mention, re.I):
            add("block", "brand_claim", f"no unverifiable claims about {brand}")

    # Hook
    hook = car["hook"]
    if len(hook) < 12:
        add("block", "hook_short", "hook headline is too short to work")
    if GENERIC_HOOK_RE.search(hook):
        add("block", "hook_generic", f"hook is generic: '{hook}'")

    seen_sentences: dict[str, int] = {}
    for s in value:
        n = s["index"]
        text = slide_text(s)
        plain = strip_markup(text)
        if not s["headline"].strip():
            add("block", "empty_headline", "slide has no headline", n)
        if len(strip_markup(s["headline"])) > 110:
            add("block", "headline_long", "headline over 110 characters", n)
        if len(strip_markup(s["body"])) > 260:
            add("block", "body_long", "body over 260 characters", n)
        if len(plain.split()) > 70:
            add("block", "too_many_words", f"{len(plain.split())} words on one slide (max ~60)", n)
        if PROMO_RE.search(plain):
            add("block", "promo_leak", f"promotional wording is not allowed: '{PROMO_RE.search(plain).group(0)}'", n)
        if re.search(r"\bporn", plain, re.I):
            add("block", "uncensored", "uncensored word", n)
        if english_ratio(plain) < 0.97:
            add("block", "language", "non-English text detected", n)
        for sm in SHAME_RE.finditer(plain):
            # Describing how someone FEELS ("you feel worthless after") is empathy, not shaming.
            if SAFE_SHAME_CONTEXT_RE.search(plain[:sm.start()]):
                continue
            add("block", "shaming", f"shaming language: '{sm.group(0)}' (fine only when describing a feeling)", n)
            break
        for pat, why in BANNED_CLAIMS:
            if re.search(pat, plain, re.I):
                add("block", "unsupported_claim", f"{why}: '{re.search(pat, plain, re.I).group(0)}'", n)
        bad_cites = [c for c in s["citations"] if c not in ev]
        if bad_cites:
            add("block", "bad_citation", f"unknown evidence ids {bad_cites}", n)
        cited = [ev[c] for c in s["citations"] if c in ev]
        research_cited = [e for e in cited if e["level"] != "practice"]
        if CLAIM_WORDS_RE.search(plain) and not research_cited:
            add("block", "uncited_claim", f"research/statistic wording without a citation: '{CLAIM_WORDS_RE.search(plain).group(0)}'", n)
        if not research_cited:
            for sent in re.split(r"(?<=[.!?])\s+|\n+", plain):
                if BRAIN_WORD_RE.search(sent) and BRAIN_MECHANISM_RE.search(sent):
                    add("block", "uncited_brain_claim",
                        f"brain/dopamine mechanism stated without a citation: '{sent.strip()[:80]}'", n)
                    break
        allowed = {normalize_number(x) for e in cited for x in e.get("numbers", []) if re.match(r"^[\d.,]+$", x)}
        for num, is_pct in extract_numbers(plain):
            val = normalize_number(num)
            if val in allowed:
                continue
            fnum = float(val)
            pos = plain.find(num)
            after = plain[pos + len(num):][:14]
            if not is_pct and re.search(LABEL_NUM_RE, plain[max(0, pos - 12):pos], re.I) and fnum <= 365:
                continue                                     # "Day 14", "Week 3", "Step 2"
            if not is_pct and re.match(r"\s*:\s*\d{2}\s*(am|pm)", after, re.I) and fnum <= 12:
                continue                                     # clock times like "11:45 PM"
            if not is_pct and "." not in val and fnum <= 12:
                continue                                     # list counts, "3 AM", "2 weeks"
            if not is_pct and re.match(TIME_UNIT_RE, after, re.I) and fnum <= 365:
                continue                                     # "30 minutes", "90 days"
            add("block", "unsourced_number", f"number '{num}{'%' if is_pct else ''}' is not backed by a cited source", n)
        # Spelled-out quantities stated as facts ("forty percent", "ten times more likely", "sixteen hours").
        for m in WORD_NUM_RE.finditer(plain):
            val = _WORD_NUMS[m.group(1).lower()] + (_WORD_NUMS[m.group(2).lower()] if m.group(2) else 0)
            unit = m.group(3).lower()
            if str(val) in allowed:
                continue
            is_time = re.match(r"(hours?|days?|minutes?|weeks?|months?|years?)", unit)
            if is_time and val <= 12:
                continue
            add("block" if not is_time else "warn", "unsourced_word_number",
                f"'{m.group(0)}' reads as a factual quantity; cite a source or rephrase", n)
        for sent in sentences(plain):
            key = sent.lower()
            if key in seen_sentences:
                add("block", "duplicate_sentence", f"sentence repeated from slide {seen_sentences[key]}", n)
            seen_sentences[key] = n

    for a, b in zip(value, value[1:]):
        if similarity(slide_text(a), slide_text(b)) > 0.7:
            add("block", "duplicate_slide", f"slides {a['index']} and {b['index']} say nearly the same thing", b["index"])

    # Readability (value slides)
    joined = " ".join(strip_markup(slide_text(s)) for s in value)
    fre = flesch_reading_ease(joined)
    if fre < 25:
        add("block", "readability", f"too hard to read on mobile (Flesch {fre:.0f})")
    elif fre < 45:
        add("warn", "readability", f"dense copy (Flesch {fre:.0f})")

    # CTAs
    if not car["secondary_cta"] or not re.search(r"\b(save|share|send|keep|screenshot|forward|tag|bookmark|pass)\w*\b",
                                                  car["secondary_cta"], re.I):
        add("block", "secondary_cta", "missing a save/share call to action")
    # Caption & hashtags
    cap = car["caption"]
    if not (60 <= len(cap) <= 1500):
        add("block", "caption_length", f"caption length {len(cap)} outside 60-1500")
    if re.search(r"\bporn", cap, re.I):
        add("block", "caption_uncensored", "caption contains the uncensored word")
    if PROMO_RE.search(cap):
        add("block", "caption_promo", f"caption must not contain download/store/link wording: '{PROMO_RE.search(cap).group(0)}'")
    if len(BRAND_RE.findall(cap)) > 1:
        add("block", "caption_brand", f"caption mentions {brand} more than once")
    if not re.search(r"\b(save|share|send)\b", cap, re.I):
        add("warn", "caption_cta", "caption lacks a save/share ask")
    if not (4 <= len(car["hashtags"]) <= 10):
        add("block", "hashtags", f"{len(car['hashtags'])} hashtags (need 4-10)")

    # Memory (no reworded repeats)
    if memory is not None:
        mcfg = settings.section("memory")
        sim, match = memory.most_similar(car["hook"], "hook", mcfg.get("lookback_days", 60), before=car["batch_date"])
        if sim >= mcfg.get("hook_similarity_threshold", 0.55):
            add("block", "repeat_hook", f"hook too similar to a past hook: '{match[:90]}' ({sim:.2f})")
        sim, match = memory.most_similar(car["topic"], "topic", mcfg.get("lookback_days", 60), before=car["batch_date"])
        if sim >= mcfg.get("topic_similarity_threshold", 0.6):
            add("block", "repeat_topic", f"topic too similar to a past topic: '{match[:90]}' ({sim:.2f})")

    # Originality vs research sources: no 6-word sequence copied.
    if trend_texts:
        from .originality import copied_sequences
        hits = copied_sequences(joined, trend_texts, n=6)
        if hits:
            add("block", "copied_text", f"copies source wording: '{hits[0]}'")
    return issues


def grammar_check(car: dict, settings) -> list[dict]:
    """LanguageTool public API (free). Network failure → a warning, never a silent pass."""
    cfg = settings.section("grammar")
    if not cfg.get("enabled", True):
        return []
    slides = [s for s in car["content"]["slides"] if s["role"] != "cta"]
    text = "\n\n".join(strip_markup(slide_text(s)).replace("p*rn", "porn") for s in slides)
    try:
        resp = request("POST", cfg["languagetool_url"], data={"text": text, "language": "en-US",
                                                               "disabledCategories": "STYLE,TYPOGRAPHY,REDUNDANCY,CASING"},
                       retries=2, timeout=40)
    except Exception as exc:  # noqa: BLE001
        return [{"severity": "warn", "code": "grammar_unavailable", "slide": None, "msg": f"LanguageTool unavailable: {exc}"}]
    issues = []
    ignore = {"rezenit", "nofap", "rizz", "doomscroll", "doomscrolling", "p0rn"}
    # Cited author surnames (e.g. "Gola") are not typos.
    for e in settings.evidence:
        ignore |= {w.lower().strip(",.&") for w in re.findall(r"[A-ZÀ-Ž][\w'’-]+", e.get("short", ""))}
    for m in resp.json().get("matches", []):
        word = text[m["offset"]:m["offset"] + m["length"]]
        if word.lower() in ignore:
            continue
        # Accept both British and American spelling.
        if "british" in m.get("message", "").lower() or m.get("rule", {}).get("id", "").startswith(("EN_GB", "MORFOLOGIK_RULE_EN_US")) \
                and re.search(r"(our|ise|yse|tre|ence|ogue|lled|lling)\b", word.lower()):
            continue
        cat = m.get("rule", {}).get("category", {}).get("id", "")
        sev = "block" if cat in ("TYPOS", "GRAMMAR") and m.get("replacements") else "warn"
        issues.append({"severity": sev, "code": f"grammar_{cat.lower()}", "slide": None,
                       "msg": f"{m.get('message', '')[:100]} → '{word}'"
                              + (f" (suggest '{m['replacements'][0]['value']}')" if m.get("replacements") else "")})
    # Spelling slips are blocking only if there are several; one is reported as a warning.
    blocks = [i for i in issues if i["severity"] == "block"]
    if len(blocks) <= 1:
        for i in blocks:
            i["severity"] = "warn"
    return issues


def blocking(issues: list[dict]) -> list[str]:
    return [f"{'slide ' + str(i['slide']) + ': ' if i.get('slide') else ''}{i['msg']}" for i in issues
            if i["severity"] == "block"]
