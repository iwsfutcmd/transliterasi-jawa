"""Javanese sentences from the held-out Wikipedia articles, to measure the segmenter on.

    python tools/sample_heldout.py <held-out text from count_wikimedia.py> > data/eval/wikipedia.txt

Keeps sentences of 5 to 25 words in Latin letters and ordinary punctuation, with no digits or
colons (category lines), at least 80% of whose words are in the lexicon, and with one of
Javanese's commonest function words (so not Indonesian or English). 2,000 of them, chosen with a fixed seed. Wikipedia text: CC BY-SA
4.0.
"""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from transliterasi_jawa.lexicon import default, key  # noqa: E402

JAVANESE = {"ing", "lan", "iku", "iki", "kang", "sing", "ana", "ora", "saka", "uga", "karo", "dadi",
            "punika", "ingkang", "wonten", "kanthi", "déning", "dening", "minangka", "kanggo"}
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÉÈ])")
ALLOWED = re.compile(r"[A-Za-zÉÈéèêÊ' ,.;!?\-]+")
N = 2000


def main(held: Path) -> None:
    lexicon = default()
    found = []
    for article in held.read_text().split("\n\x00\n"):
        for paragraph in article.split("\n"):
            for sentence in SENTENCE.split(paragraph.strip()):
                words = re.findall(r"[^\W\d_]+(?:['-][^\W\d_]+)*", sentence)
                if not 5 <= len(words) <= 25 or not ALLOWED.fullmatch(sentence) or ":" in sentence:
                    continue
                if not {w.lower() for w in words} & JAVANESE:
                    continue
                known = sum(1 for w in words if lexicon.get(key(w)))
                if known >= 0.8 * len(words):
                    found.append(sentence)
    found = sorted(set(found))
    random.Random(7).shuffle(found)
    for sentence in found[:N]:
        print(sentence)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
