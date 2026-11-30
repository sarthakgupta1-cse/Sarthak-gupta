"""Text utilities: slugs, censoring, similarity, readability, number extraction."""
from __future__ import annotations

import re
import unicodedata

STOPWORDS = set("""a an the and or but if then so of to in on at for with from by as is are was were be been being it its
this that these those you your yours i me my we our they them their he she his her not no do does did done just
than too very can will would should could have has had what when why how who which there here about into over
after before up down out off again more most some any each other such only own same s t don now""".split())


def slugify(text: str, max_len: int = 48) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = text.replace("*", "")
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").upper()
    if len(text) > max_len:
        text = text[:max_len].rsplit("_", 1)[0] or text[:max_len]
    return text or "CAROUSEL"


_PORN_RE = re.compile(r"\b(p)(o)(rn)", re.IGNORECASE)


def censor(text: str) -> str:
    """porn -> p*rn (keeps case of first letter). Idempotent."""
    return _PORN_RE.sub(lambda m: f"{m.group(1)}*{m.group(3)}", text)


def strip_markup(text: str) -> str:
    text = re.sub(r"\[\[(.+?)\]\]", r"\1", text or "")
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    return re.sub(r"<[^>]+>", "", text)


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9*']+", strip_markup(text).lower())


def content_words(text: str) -> set[str]:
    return {w for w in words(text) if w not in STOPWORDS and len(w) > 2}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def trigrams(text: str) -> set[str]:
    s = re.sub(r"\s+", " ", strip_markup(text).lower()).strip()
    return {s[i:i + 3] for i in range(max(0, len(s) - 2))}


def similarity(a: str, b: str) -> float:
    """Blend of word-set and character-trigram similarity (0..1)."""
    return 0.5 * jaccard(content_words(a), content_words(b)) + 0.5 * jaccard(trigrams(a), trigrams(b))


def ngrams(tokens: list[str], n: int) -> set[tuple]:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


_NUM_RE = re.compile(r"(?<![A-Za-z])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(%|percent)?")


def extract_numbers(text: str) -> list[tuple[str, bool]]:
    """Return (normalized_number, is_percent) for every number in text."""
    out = []
    for m in _NUM_RE.finditer(strip_markup(text)):
        out.append((m.group(1).replace(",", ""), bool(m.group(2))))
    return out


def normalize_number(n: str) -> str:
    n = n.replace(",", "")
    if "." in n:
        n = n.rstrip("0").rstrip(".") if not n.endswith(".0") else n[:-2]
    return n


def count_syllables(word: str) -> int:
    word = word.lower().strip("*'")
    if not word:
        return 0
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1 and not word.endswith("le"):
        n -= 1
    return max(1, n)


def flesch_reading_ease(text: str) -> float:
    plain = strip_markup(text)
    sentences = max(1, len(re.findall(r"[.!?]+", plain)) or 1)
    ws = re.findall(r"[A-Za-z*']+", plain)
    if not ws:
        return 100.0
    syll = sum(count_syllables(w) for w in ws)
    return 206.835 - 1.015 * (len(ws) / sentences) - 84.6 * (syll / len(ws))


def english_ratio(text: str) -> float:
    ws = words(text)
    if not ws:
        return 1.0
    ascii_ok = sum(1 for w in ws if all(ord(c) < 128 for c in w))
    return ascii_ok / len(ws)


def sentences(text: str) -> list[str]:
    plain = strip_markup(text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", plain) if len(s.strip()) > 12]
