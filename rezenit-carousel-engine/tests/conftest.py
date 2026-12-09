import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("REZENIT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("REZENIT_OUTPUT_DIR", str(tmp_path / "output"))
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN", "GEMINI_API_KEY",
              "BRAVE_SEARCH_API_KEY", "SUPABASE_URL", "MONID_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("REPORT_RECIPIENT", "reports@example.com")
    from rezenit.config import load_settings
    load_settings.cache_clear()
    s = load_settings()
    s.raw["grammar"]["enabled"] = False     # no network in unit tests
    yield s
    load_settings.cache_clear()


WORDS = ("amber basalt cedar delta ember fjord granite harbor indigo juniper kelp lantern meadow nickel orchid pebble "
         "quartz raven saffron tundra umber velvet willow xenon yarrow zephyr anchor beacon canyon dune estuary falcon "
         "glacier heron island jasper kestrel lagoon marble nebula oasis prairie quill reef summit thistle").split()


class FakeLLM:
    """Deterministic stand-in for the LLM: writes unique, rule-abiding carousels for any requested slots."""

    def __init__(self, seed=0):
        self.calls = 0
        self.model_used = "fake"
        self.rng = random.Random(seed)

    def available(self):
        return True

    def _w(self, n):
        return " ".join(self.rng.sample(WORDS, n))

    def complete_json(self, system, user, temperature=None, max_tokens=None, task="write"):
        import json
        self.calls += 1
        if "strict editor" in system:
            return {"reviews": []}
        data = json.loads(user[user.index("{"):])
        cars = []
        for slot in data["slots"]:
            n = slot["total_slides"]
            slides = [{"role": "hook" if i == 0 else "value", "headline": f"The {self._w(3)} habit nobody notices",
                       "body": f"Try one small change with {self._w(2)} tonight.", "visual": {"type": "none"},
                       "citations": []} for i in range(n)]
            slides[1]["visual"] = {"type": "checklist", "items": ["Charge the phone outside", "Text one friend"]}
            slides[-1]["body"] = "A friend, a journal, or a blocker like RezenIt's can all add friction."
            cars.append({"slot": slot["slot"], "topic": f"{self._w(4)} and late night p*rn urges",
                         "concept": "test", "inspired_by": [], "metaphor": self._w(2), "visual_concept": "test",
                         "slides": slides, "secondary_cta": "Save this for the next hard night.",
                         "feature": slot["feature_hint_for_the_single_brand_mention"],
                         "caption": "A practical idea for the next late night. Save this and share it with a friend "
                                    "who is working on the same thing.",
                         "hashtags": ["#quitp0rn", "#habits", "#recovery", "#rezenit", "#selfimprovement"]})
        return {"carousels": cars}
