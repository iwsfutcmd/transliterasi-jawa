"""How many of a text's word boundaries come back from aksara, with and without the segmenter.

    python tools/evaluate.py [data/eval/review.txt data/eval/wikipedia.txt] [--show N]

Each sentence is written in aksara (Simplified, and Traditional by way of JGST), read back with
jv-Latn-t-jv-java or jv-Latn-t-jv-java-m0-trad, and then segmented. Its word boundaries are
compared with the sentence's own spaces, on its letters alone: case, accents, apostrophes and h
are set aside (h, because the segmenter drops the ha of a word that starts with a vowel). A
sentence whose letters do not come back the same (numbers, other spellings) is skipped.

found: boundaries in the sentence that the output has; false: boundaries in the output that the
sentence does not have, that is, spaces inside a word.

taling: where the sentence writes é or è and the output reads taling (é or è), how often the two
agree. The aksara do not say which; the transforms read è where they show that the syllable closes
a root or a word, and the segmenter gives each word it finds its standard spelling's (taling.py).
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa.lexicon import key  # noqa: E402
from transliterasi_jawa.segment import segment  # noqa: E402
from transliterasi_jawa.transforms import to_aksara, to_latin  # noqa: E402

WORDS = re.compile(r"[^\W\d_](?:[^\W\d_]|[\u0300-\u036f\u02c6'\u2018\u2019\u02bf-])*")


def skeleton(text: str) -> tuple[str, set[int]]:
    letters, bounds = "", set()
    for word in WORDS.findall(text):
        k = key(word).replace("h", "")
        if not k:
            continue
        if letters:
            bounds.add(len(letters))
        letters += k
    return letters, bounds


def taling(gold: str, read: str) -> collections.Counter:
    """Pairs (as written, as read) at each taling of `read` that `gold` writes é or è."""
    def letters(text: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFC", text.lower()) if c.isalpha() and c != "h")

    def bare(text: str) -> str:
        return "".join(unicodedata.normalize("NFD", c)[0] for c in text)

    g, r = letters(gold), letters(read)
    if bare(g) != bare(r):
        return collections.Counter()
    return collections.Counter((a, b) for a, b in zip(g, r) if a in "éè" and b in "éè")


def measure(sentences: list[str], show: int) -> None:
    for traditional in (False, True):
        totals = collections.Counter()
        wrong: list[tuple[str, str]] = []
        for sentence in sentences:
            gold, want = skeleton(sentence)
            read = to_latin(to_aksara(sentence, traditional), traditional)
            spaced = segment(read)
            base, base_bounds = skeleton(read)
            seg, seg_bounds = skeleton(spaced)
            if gold != base or gold != seg:
                totals["skipped"] += 1
                continue
            totals["sentences"] += 1
            totals["boundaries"] += len(want)
            totals["transform found"] += len(want & base_bounds)
            totals["transform false"] += len(base_bounds - want)
            totals["segmented found"] += len(want & seg_bounds)
            totals["segmented false"] += len(seg_bounds - want)
            if seg_bounds - want:
                wrong.append((sentence, spaced))
            for (a, b), n in taling(sentence, spaced).items():
                totals["taling"] += n
                totals["taling agree"] += n * (a == b)
                totals[f"taling {a}{b}"] += n
        name = "Traditional" if traditional else "Simplified"
        b = totals["boundaries"] or 1
        print(f"  {name}: {totals['sentences']} sentences ({totals['skipped']} skipped), "
              f"{totals['boundaries']} boundaries; transform alone finds "
              f"{totals['transform found']} ({100 * totals['transform found'] / b:.0f}%), "
              f"{totals['transform false']} false; with the segmenter "
              f"{totals['segmented found']} ({100 * totals['segmented found'] / b:.0f}%), "
              f"{totals['segmented false']} false")
        t = totals["taling"] or 1
        print(f"    taling: {totals['taling']} that the sentence writes é or è; "
              f"{totals['taling agree']} ({100 * totals['taling agree'] / t:.0f}%) as written "
              f"(é read é {totals['taling éé']}, è read è {totals['taling èè']}, "
              f"è read é {totals['taling èé']}, é read è {totals['taling éè']})")
        for sentence, spaced in wrong[:show]:
            print(f"      {sentence}\n    → {spaced}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", type=Path,
                    default=[ROOT / "data/eval/review.txt", ROOT / "data/eval/wikipedia.txt"])
    ap.add_argument("--show", type=int, default=0, help="print up to N sentences with false spaces")
    args = ap.parse_args()
    for path in args.files:
        print(path.name)
        measure([l for l in path.read_text().splitlines() if l.strip()], args.show)


if __name__ == "__main__":
    main()
