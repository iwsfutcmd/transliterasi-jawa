"""data/lexicon.tsv, the segmenter's word list, from data/rw.txt and data/wikimedia.tsv.

    python tools/build_lexicon.py

Each row is a word, its count in the Wikimedia dumps, and where it was found: `r` for Robson &
Wibisono, `w` for Wikimedia. A word found only in Robson & Wibisono counts 1.

Robson & Wibisono's list has English glosses that the EPUB sets in bold by mistake (*cook*,
*with*). A word is taken for one of those, and left out, when it is at least a word in a million
in English (wordfreq) and less than half as frequent in the Javanese dumps; words with a hyphen or
apostrophe (*was-was*, *he-eh*) and capitalized ones (*Wage*) are kept. A Javanese word left out
this way is still in the lexicon if the dumps have it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import icu
from wordfreq import word_frequency

DATA = Path(__file__).resolve().parents[1] / "data"
ENGLISH_MIN = 1e-6
RATIO = 0.5


def main() -> None:
    counts: dict[str, int] = {}
    for line in (DATA / "wikimedia.tsv").read_text().splitlines():
        word, n = line.split("\t")
        counts[word] = int(n)
    total = sum(counts.values())
    rw: set[str] = set()
    dropped = []
    for word in (DATA / "rw.txt").read_text().splitlines():
        lower = word.lower()
        english = word_frequency(lower, "en")
        plain = word == lower and not any(c in word for c in "-'")
        if plain and english >= ENGLISH_MIN and counts.get(lower, 0) / total < RATIO * english:
            dropped.append(word)
            continue
        rw.add(lower)
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    with (DATA / "lexicon.tsv").open("w") as out:
        for word in sorted(rw | counts.keys(), key=collator.getSortKey):
            sources = ("r" if word in rw else "") + ("w" if word in counts else "")
            out.write(f"{word}\t{counts.get(word, 1)}\t{sources}\n")
    print(f"{len(rw)} from Robson & Wibisono ({len(dropped)} taken for English and left out), "
          f"{len(counts)} from Wikimedia", file=sys.stderr)


if __name__ == "__main__":
    main()
