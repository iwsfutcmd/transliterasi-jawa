"""How many of a text's word boundaries come back from aksara, with and without the segmenter.

    python tools/evaluate.py [data/eval/review.txt data/eval/wikipedia.txt] [--show N]

Each sentence is written in aksara (Simplified, and Traditional by way of JGST), read back with
jv-Latn-t-jv-java or jv-Latn-t-jv-java-m0-trad, and then segmented. Its word boundaries are
compared with the sentence's own spaces, on its letters alone: case, accents, apostrophes and h
are set aside (h, because the segmenter drops the ha of a word that starts with a vowel). A
sentence whose letters do not come back the same (numbers, other spellings) is skipped.

found: boundaries in the sentence that the output has; false: boundaries in the output that the
sentence does not have, that is, spaces inside a word.

Simplified, KAJ: the sentence written in aksara as KAJ writes Simplified (2021, pp. 39-51: a
root's last consonant twice before a suffix, tulisan ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀), read back and segmented. once:
consonants written twice that the output writes once again, as the sentence does; twice: those
it keeps twice; dropped: letters of the sentence it leaves out. Boundaries are counted in the
sentences whose letters come back the same; h is set aside, so a ha written twice is not counted.

taling: where the sentence writes é or è and the output reads taling (é or è), how often the two
agree. The aksara do not say which; the transforms read è where they show that the syllable closes
a root or a word, and the segmenter gives each word it finds its standard spelling's (taling.py).
"""

from __future__ import annotations

import argparse
import collections
import difflib
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import andhahan  # noqa: E402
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
            spaced = segment(read, traditional=traditional)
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
    kaj(sentences, show)


def doubled(sentence: str) -> str:
    """The sentence with each word as Simplified aksara write it at its suffixes."""
    return WORDS.sub(lambda m: andhahan.respell(m.group()), sentence)


def kaj(sentences: list[str], show: int) -> None:
    totals = collections.Counter()
    wrong: list[tuple[str, str]] = []
    for sentence in sentences:
        gold, want = skeleton(sentence)
        written = doubled(sentence)
        read = to_latin(to_aksara(written), False)
        if skeleton(read)[0] != skeleton(written)[0]:
            totals["skipped"] += 1
            continue
        spaced = segment(read)
        seg, seg_bounds = skeleton(spaced)
        totals["sentences"] += 1
        twice = len(skeleton(written)[0]) - len(gold)
        totals["doubled"] += twice
        ops = difflib.SequenceMatcher(None, gold, seg, autojunk=False).get_opcodes()
        kept = sum(j2 - j1 for op, i1, i2, j1, j2 in ops if op in ("insert", "replace"))
        lost = sum(i2 - i1 for op, i1, i2, j1, j2 in ops if op in ("delete", "replace"))
        totals["twice"] += kept
        totals["dropped"] += lost
        if lost:
            wrong.append((sentence, spaced))
        if seg == gold:
            totals["same"] += 1
            totals["boundaries"] += len(want)
            totals["found"] += len(want & seg_bounds)
            totals["false"] += len(seg_bounds - want)
            if seg_bounds - want:
                wrong.append((sentence, spaced))
    b = totals["boundaries"] or 1
    print(f"  Simplified, KAJ: {totals['sentences']} sentences ({totals['skipped']} skipped), "
          f"{totals['doubled']} consonants written twice: {totals['doubled'] - totals['twice']} "
          f"once, {totals['twice']} twice; {totals['dropped']} dropped")
    print(f"    {totals['same']} sentences with their letters, {totals['boundaries']} boundaries: "
          f"with the segmenter {totals['found']} ({100 * totals['found'] / b:.0f}%), "
          f"{totals['false']} false")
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
