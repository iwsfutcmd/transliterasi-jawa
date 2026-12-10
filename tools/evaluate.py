"""How many of a text's word boundaries come back from aksara, with and without the segmenter.

    python tools/evaluate.py [data/eval/review.txt data/eval/wikipedia.txt] [--show N]

Each sentence is written in aksara (Simplified, and Traditional by way of JGST), read back with
jv-Latn-t-jv-java or jv-Latn-t-jv-java-m0-trad, and then segmented. Its word boundaries are
compared with the sentence's own spaces, on its letters alone: case, accents, apostrophes and h
are set aside (h, because the segmenter drops the ha of a word that starts with a vowel). A
sentence whose letters do not come back the same (numbers, other spellings) is skipped.

found: boundaries in the sentence that the output has; false: boundaries in the output that the
sentence does not have, that is, spaces inside a word.
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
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
        name = "Traditional" if traditional else "Simplified"
        b = totals["boundaries"] or 1
        print(f"  {name}: {totals['sentences']} sentences ({totals['skipped']} skipped), "
              f"{totals['boundaries']} boundaries; transform alone finds "
              f"{totals['transform found']} ({100 * totals['transform found'] / b:.0f}%), "
              f"{totals['transform false']} false; with the segmenter "
              f"{totals['segmented found']} ({100 * totals['segmented found'] / b:.0f}%), "
              f"{totals['segmented false']} false")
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
