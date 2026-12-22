"""The word list the segmenter looks words up in (data/lexicon.tsv)."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().with_name("_data")
if not DATA.is_dir():  # source checkout
    DATA = Path(__file__).resolve().parents[2] / "data"

# Marks that say nothing about which word it is: ˆ (a swara inside a word), apostrophes and ‘ain,
# hyphens. Accents are folded too: Wikipedia writes é, è and e for the same vowel.
IGNORED = re.compile("[ˆ'‘’ʼʿ\\-]")


def key(word: str) -> str:
    """What a word is looked up by: lowercase, without accents, apostrophes or hyphens."""
    decomposed = unicodedata.normalize("NFD", IGNORED.sub("", word).lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


@dataclass
class Entry:
    count: int
    rw: bool  # in Robson & Wibisono


class Lexicon:
    def __init__(self, entries: dict[str, Entry], pairs: set[tuple[str, str]] = frozenset(),
                 hyphen_at: dict[str, list[int]] | None = None):
        self.entries = entries
        self.pairs = pairs  # (first, second) of hyphenated words (pangarep-arep), as keys
        self.hyphen_at = hyphen_at or {}  # where a word's hyphens go, if it is mostly written so
        self.total = sum(e.count for e in entries.values())

    @classmethod
    def read(cls, path: Path) -> Lexicon:
        entries: dict[str, Entry] = {}
        pairs: set[tuple[str, str]] = set()
        hyphenated: dict[str, tuple[int, list[int]]] = {}
        plain: dict[str, int] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            word, count, sources = line.split("\t")
            k = key(word)
            if "-" in word and int(count) >= 3:
                parts = [key(p) for p in word.split("-")]
                if len(parts) == 2:
                    pairs.add((parts[0], parts[1]))
                at = [sum(len(p) for p in parts[: i + 1]) for i in range(len(parts) - 1)]
                if int(count) > hyphenated.get(k, (0, []))[0]:
                    hyphenated[k] = (int(count), at)
            elif "-" not in word:
                plain[k] = plain.get(k, 0) + int(count)
            e = entries.setdefault(k, Entry(0, False))
            e.count += int(count)
            e.rw = e.rw or "r" in sources
        hyphen_at = {k: at for k, (n, at) in hyphenated.items() if n >= plain.get(k, 0)}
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
def default() -> Lexicon:
    return Lexicon.read(DATA / "lexicon.tsv")
