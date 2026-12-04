"""Configuration: YAML files + environment secrets + paths."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DESIGN_DIR = ROOT / "design"
FONTS_DIR = DESIGN_DIR / "fonts"
ASSETS_DIR = DESIGN_DIR / "assets"


def _load_yaml(name: str) -> dict:
    with open(CONFIG_DIR / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _load_dotenv() -> None:
    """Minimal .env loader for local runs (never used in CI)."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    raw: dict
    brand: dict
    evidence: list[dict]
    creators: dict
    creative: dict
    research: dict
    designs: dict = field(default_factory=dict)
    story: dict = field(default_factory=dict)       # config/story.yaml (photo-carousel look)
    data_dir: Path = ROOT / "data"
    output_dir: Path = ROOT / "output"

    # --- convenience accessors -------------------------------------------------
    @property
    def tz(self) -> str:
        return self.raw.get("timezone", "Asia/Kolkata")

    @property
    def batch(self) -> dict:
        return self.raw["batch"]

    @property
    def creator_ids(self) -> list[str]:
        return list(self.batch["creators"])

    def evidence_by_id(self) -> dict[str, dict]:
        return {e["id"]: e for e in self.evidence}

    def section(self, name: str) -> dict:
        return self.raw.get(name, {}) or {}

    # --- secrets -----------------------------------------------------------------
    @staticmethod
    def google_configured() -> bool:
        return all(env(k) for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"))

    @staticmethod
    def llm_configured() -> bool:
        return bool(env("GEMINI_API_KEY"))

    @staticmethod
    def report_recipient() -> str | None:
        return env("REPORT_RECIPIENT")

    def state_backend(self) -> str:
        choice = (self.section("state").get("backend") or "auto").lower()
        if choice == "auto":
            return "drive" if self.google_configured() else "local"
        return choice


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    _load_dotenv()
    raw = _load_yaml("settings.yaml")
    creators = _load_yaml("creators.yaml")["creators"]
    designs = {}
    for cid, c in creators.items():
        with open(ROOT / c["design_file"], encoding="utf-8") as fh:
            designs[cid] = json.load(fh)
    s = Settings(
        raw=raw,
        brand=_load_yaml("brand.yaml"),
        evidence=_load_yaml("evidence.yaml")["sources"],
        creators=creators,
        creative=_load_yaml("creative.yaml"),
        research=_load_yaml("research.yaml"),
        designs=designs,
        story=_load_yaml("story.yaml") if (CONFIG_DIR / "story.yaml").exists() else {},
    )
    s.data_dir = Path(env("REZENIT_DATA_DIR", str(ROOT / "data")))
    s.output_dir = Path(env("REZENIT_OUTPUT_DIR", str(ROOT / "output")))
    s.data_dir.mkdir(parents=True, exist_ok=True)
    s.output_dir.mkdir(parents=True, exist_ok=True)
    return s


def chromium_executable() -> str | None:
    """Optional explicit Chromium path (e.g. a preinstalled browser)."""
    return env("CHROMIUM_EXECUTABLE")


def as_jsonable(obj: Any) -> Any:
    return json.loads(json.dumps(obj, default=str))
