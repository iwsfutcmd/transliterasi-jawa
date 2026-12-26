"""The word list the segmenter looks words up in (data/lexicon.tsv)."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().with_name("_data")
if not DATA.is_dir():  # source checkout
    DATA = Path(__file__).resolve().parents[2] / "data"

# The word lists that are Katantra's: counts, the aksara texts' spellings, the owner's rulings.
WORDS = Path(__file__).resolve().with_name("_words")
if not WORDS.is_dir():
    WORDS = Path(__file__).resolve().parents[2] / "katantra/words/jv"

# Marks that say nothing about which word it is: ˆ (a swara inside a word), apostrophes and ‘ain,
# hyphens. Accents are folded too: Wikipedia writes é, è and e for the same vowel.
IGNORED = re.compile("[ˆ'‘’ʼʿ\\-]")


def key(word: str) -> str:
    """What a word is looked up by: lowercase, without accents, apostrophes or hyphens."""
    if word.isascii():
        return word.replace("-", "").replace("'", "").lower()
    decomposed = unicodedata.normalize("NFD", IGNORED.sub("", word).lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


@dataclass(slots=True)
class Entry:
    count: int
    rw: bool  # in Robson & Wibisono


class Lexicon:
    def __init__(self, entries: Mapping[str, Entry], pairs: set[tuple[str, str]] = frozenset(),
                 hyphen_at: dict[str, list[int]] | None = None, *, total: int | None = None):
        self.entries = entries
        self.pairs = pairs  # (first, second) of hyphenated words (pangarep-arep), as keys
        self.hyphen_at = hyphen_at or {}  # where a word's hyphens go, if it is mostly written so
        self.total = total if total is not None else sum(e.count for e in entries.values())

    @classmethod
    def read(cls, path: Path) -> Lexicon:
        entries: dict[str, Entry] = {}
        pairs: set[tuple[str, str]] = set()
        hyphenated: dict[str, tuple[int, list[int]]] = {}
        # Only hyphenated keys need a separate count. Subtract every hyphenated
        # occurrence from the total, even spellings too rare to choose below.
        with_hyphens: dict[str, int] = {}
        with path.open(encoding="utf-8") as lines:
            for line in lines:
                word, raw_count, sources = line.split("\t")
                count = int(raw_count)
                k = key(word)
                e = entries.setdefault(k, Entry(0, False))
                e.count += count
                e.rw = e.rw or "r" in sources
                if "-" not in word:
                    continue
                with_hyphens[k] = with_hyphens.get(k, 0) + count
                if count < 3:
                    continue
                parts = [key(p) for p in word.split("-")]
                if len(parts) == 2:
                    pairs.add((parts[0], parts[1]))
                if k not in hyphenated or count > hyphenated[k][0]:
                    at = [sum(len(p) for p in parts[:i]) for i in range(1, len(parts))]
                    hyphenated[k] = (count, at)
        hyphen_at = {k: at for k, (n, at) in hyphenated.items()
                     if n >= entries[k].count - with_hyphens[k]}
        return cls(entries, pairs, hyphen_at)

    def get(self, word_key: str) -> Entry | None:
        return self.entries.get(word_key)

    def hyphenated(self, first: str, second: str) -> bool:
        return (first, second) in self.pairs

    def hyphens(self, word_key: str) -> list[int]:
        return self.hyphen_at.get(word_key, [])

    def cost(self, entry: Entry) -> float:
        """-log of the word's probability."""
        return self.cost_of(entry.count)

    def cost_of(self, count: int) -> float:
        """-log of the probability of a word written `count` times."""
        return -math.log(count / self.total)


@cache
def compiled():
    """Open the optional release data lazily, including for Latin-only installs."""
    from transliterasi_jawa import aksara_segment
    return aksara_segment.database()


@cache
def default() -> Lexicon:
    db = compiled()
    if db is not None:
        return db.lexicon()
    return Lexicon.read(DATA / "lexicon.tsv")
