from rezenit.content import quality
from rezenit.util.text import censor, extract_numbers, slugify


def plan(n=6, **kw):
    return {"creator": "tanmay", "sequence_number": 1, "slide_count": n, "category": "checklist", "design_style": "minimal",
            "hook_style": "curiosity", "secondary_cta_type": "save", "secondary_cta_hint": "Save this.",
            "preferred_feature": "blocker", "topic_family": "open", "trend_seeds": [], **kw}


def raw(slides, **kw):
    base = {"topic": "Late night phone habits and p*rn urges", "slides": slides, "secondary_cta": "Save this for tonight.",
            "feature": "blocker",
            "caption": "A useful caption about urges that is long enough. Save this and share it.",
            "hashtags": ["#quitp0rn", "#habits", "#recovery", "#selfimprovement"]}
    base.update(kw)
    return base


def simple_slides(n, brand=True, **override):
    lines = ["The late night scroll is where most bad decisions start", "Your phone in bed makes the choice for you",
             "Boredom is a signal, not a command", "Move the charger to the kitchen tonight",
             "Tell one friend what you are working on", "Write down what happened before the urge"]
    out = [{"headline": lines[i], "body": "", "citations": []} for i in range(n)]
    if brand:
        out[-1]["body"] = "A notebook works. So does a private journal like the one in RezenIt."
    for idx, s in override.items():
        out[int(idx)].update(s)
    return out


def issues_for(settings, slides, p=None, **kw):
    p = p or plan(len(slides))
    car = quality.normalize(raw(slides, **kw), p, settings, "BATCH-2026-12-01", "2026-12-01")
    return car, {i["code"] for i in quality.check(car, p, settings) if i["severity"] == "block"}


def test_clean_carousel_passes(isolated_env):
    car, codes = issues_for(isolated_env, simple_slides(5))
    assert codes == set(), codes
    assert all(s["role"] in ("hook", "value") for s in car["content"]["slides"])
    assert car["slide_count"] == 5
    assert car["primary_cta"] == "So does a private journal like the one in RezenIt."


def test_download_and_store_wording_blocked_anywhere(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"2": {"body": "It's on the App Store today."}}))
    assert "promo_leak" in codes


def test_missing_brand_mention_is_added_quietly(isolated_env):
    """A draft with no mention gets one verified sentence instead of a costly rewrite."""
    car, codes = issues_for(isolated_env, simple_slides(5, brand=False))
    assert codes == set(), codes
    assert car["content"]["brand_mention_added"] and car["primary_cta"] == quality.BRAND_SENTENCES["blocker"]
    chat = simple_slides(5, brand=False)
    chat[-1]["visual"] = {"type": "chat", "messages": [{"from": "you", "text": "What now?"}, {"from": "me", "text": "One step."}]}
    car, codes = issues_for(isolated_env, chat)
    assert codes == set() and car["content"]["slides"][-1]["visual"]["messages"][-1]["text"].endswith("in RezenIt, so an urge has to wait.")
    for key, sentence in quality.BRAND_SENTENCES.items():   # every template is itself rule-clean
        assert key in isolated_env.brand["features"]
        assert not quality.SALES_VERBS_RE.search(sentence) and not quality.PROMO_RE.search(sentence)


def test_brand_must_appear_exactly_once(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"1": {"body": "RezenIt helps here too."}}))
    assert "brand_mentions" in codes


def test_brand_sentence_must_not_sell(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"4": {"body": "Try RezenIt tonight and see the difference."}}))
    assert "brand_sales_wording" in codes


def test_caption_and_hashtags_stay_subtle(isolated_env):
    car, codes = issues_for(isolated_env, simple_slides(5), caption="A useful caption about urges. Save this. Download RezenIt now.",
                            hashtags=["#quitp0rn", "#habits", "#recovery", "#rezenit", "#nofap"])
    assert "caption_promo" in codes
    assert "#rezenit" not in car["hashtags"]


def test_uncited_statistic_blocked(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"1": {"body": "About 37% of men struggle with this."}}))
    assert "unsourced_number" in codes and "uncited_claim" in codes


def test_cited_statistic_allowed(isolated_env):
    slides = simple_slides(5, **{"1": {"body": "A new habit took a median of 66 days to feel automatic.",
                                       "citations": ["E05"]}})
    _, codes = issues_for(isolated_env, slides)
    assert codes == set()


def test_spelled_out_numbers_caught(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"2": {"body": "Relapse is ten times more likely after that."}}))
    assert "unsourced_word_number" in codes


def test_shaming_and_brain_damage_blocked(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"1": {"body": "You are pathetic."},
                                                            "2": {"body": "It causes brain damage."}}))
    assert "shaming" in codes and "unsupported_claim" in codes


def test_brand_sentence_cannot_claim_therapy(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5, **{"4": {"body": "Talk to a friend, or the therapist in RezenIt."}}))
    assert "brand_claim" in codes


def test_wrong_slide_count_blocked(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(3), p=plan(5))
    assert "slide_count" in codes


def test_secondary_cta_required(isolated_env):
    _, codes = issues_for(isolated_env, simple_slides(5), secondary_cta="Have a nice day.")
    assert "secondary_cta" in codes


def test_censor_and_helpers():
    assert censor("Porn and porn") == "P*rn and p*rn"
    assert censor("p*rn") == "p*rn"
    assert slugify("Why urges feel so strong at 1 AM?") == "WHY_URGES_FEEL_SO_STRONG_AT_1_AM"
    assert ("2325", False) in extract_numbers("2,325 adults")


def test_reserve_library_passes_quality(isolated_env):
    from rezenit.content.engine import load_reserve
    for r in load_reserve():
        p = plan(len(r["slides"]), category=r["category"])
        car = quality.normalize({k: v for k, v in r.items() if k not in ("key", "category")}, p, isolated_env,
                                "B", "2026-12-01")
        blocks = quality.blocking(quality.check(car, p, isolated_env))
        assert not blocks, (r["key"], blocks)


# --- Regression cases from the first live run (2026-12-01) -------------------------------------------------------
def _codes(settings, body, citations=None):
    _, codes = issues_for(settings, simple_slides(5, **{"2": {"body": body, "citations": citations or []}}))
    return codes


def test_day_labels_and_clock_times_are_not_statistics(isolated_env):
    assert "unsourced_number" not in _codes(isolated_env, "Day 14 feels flat. By Day 30 it is quieter.")
    assert "unsourced_number" not in _codes(isolated_env, "It's 11:45 PM and the room is dark.")
    assert "unsourced_number" in _codes(isolated_env, "About 46 people out of every group relapse.")


def test_figurative_brain_is_fine_but_mechanisms_need_citations(isolated_env):
    assert "uncited_brain_claim" not in _codes(isolated_env, "Your tired brain wants the easy option.")
    assert "uncited_brain_claim" in _codes(isolated_env, "Every relapse rewires your brain's reward system.")
    assert "uncited_brain_claim" not in _codes(isolated_env, "Wanting can grow even when liking doesn't, in the brain's reward system.",
                                               ["E11"])


def test_describing_feelings_is_not_shaming(isolated_env):
    assert "shaming" not in _codes(isolated_env, "You feel worthless the morning after. That feeling lies.")
    assert "shaming" in _codes(isolated_env, "Stop being such a loser about it.")


def test_authority_appeals_need_citations(isolated_env):
    assert "uncited_claim" in _codes(isolated_env, "Scholars often find the rules came much later.")
    assert "uncited_claim" in _codes(isolated_env, "Experts agree this is the hardest week.")


def test_checklist_items_listed_twice_on_one_slide_are_not_duplicates(isolated_env):
    slides = simple_slides(5, **{"3": {"bullets": ["Charge the phone outside", "Text one friend tonight"],
                                       "visual": {"type": "checklist", "items": ["Charge the phone outside",
                                                                                 "Text one friend tonight"]}}})
    _, codes = issues_for(isolated_env, slides)
    assert "duplicate_sentence" not in codes
