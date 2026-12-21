"""How many of a text's word boundaries come back from aksara, with and without the segmenter.

    python tools/evaluate.py [data/eval/review.txt data/eval/wikipedia.txt] [--show N]

Each sentence is written in aksara (Simplified, and Traditional by way of JGST) and given to the
segmenter, which finds the words in the aksara and reads them with jv-Latn-t-jv-java or
jv-Latn-t-jv-java-m0-trad (aksara_segment.py); the transform alone reads them without it. Its word boundaries are
compared with the sentence's own spaces, on its letters alone: case, accents, apostrophes and h
are set aside (h, because the segmenter drops the ha of a word that starts with a vowel). A
sentence whose letters do not come back the same from the segmenter (numbers, other spellings) is
skipped; the transform's boundaries are aligned to the sentence through its letters, which may
have a letter the aksara write and PUJL does not (ꦢꦶꦪꦫꦤꦶ diyarani: diarani). The additional
all-sentences score uses that alignment for the segmenter too, including skipped sentences.

JGST: the same aksara read letter for letter (jgst.py), with the segmenter's spaces carried over;
its boundaries are aligned to the sentence through the letters, in the same sentences.

letters: of all the sentences, how many come back with their own letters from the transform
alone and from the segmenter, and in how many the segmenter changed letters the transform had
right (a word given other letters), at how many places.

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
from transliterasi_jawa import andhahan, jgst  # noqa: E402
from transliterasi_jawa.lexicon import key  # noqa: E402
from transliterasi_jawa.aksara_segment import segment_aksara  # noqa: E402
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


def aligned(gold: str, read: str, bounds: set[int]) -> set[int]:
    """Boundaries at letters of `read`, at the same letters of `gold`."""
    out = set()
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, gold, read, autojunk=False).get_opcodes():
        for p in bounds:
            if j1 <= p < j2 or (p == j2 == len(read)):
                out.add(i1 + (p - j1) if op == "equal" else i1)
    return out


def jgst_skeleton(text: str) -> tuple[str, set[int]]:
    """A JGST text's letters as PUJL's skeleton, and where its words start: not at a hyphen, nor
    at a visible pangkon (/) between letters, which is part of its word."""
    text = unicodedata.normalize("NFD", text)
    letters, bounds, last = "", set(), None
    for start, end, sk in jgst.units(text):
        if last is not None and start > last and letters and text[last:start].rstrip("\u200c") not in ("-", "/"):
            bounds.add(len(letters))
        letters += sk
        last = end
    return letters, bounds


def places(gold: str, read: str) -> int:
    """How many places two strings of letters differ at."""
    return sum(op != "equal" for op, *_ in
               difflib.SequenceMatcher(None, gold, read, autojunk=False).get_opcodes())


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
        changed: list[tuple[str, str]] = []
        for sentence in sentences:
            gold, want = skeleton(sentence)
            aksara = to_aksara(sentence, traditional)
            read = to_latin(aksara, traditional)
            spaced = segment_aksara(aksara, traditional)
            base, base_bounds = skeleton(read)
            seg, seg_bounds = skeleton(spaced)
            totals["all"] += 1
            totals["transform letters"] += gold == base
            totals["segmented letters"] += gold == seg
            projected = seg_bounds if gold == seg else aligned(gold, seg, seg_bounds)
            matched = len(want & projected)
            totals["all boundaries"] += len(want)
            totals["all found"] += matched
            # Two cuts may align to the same place. Credit only one for that boundary.
            totals["all false"] += len(seg_bounds) - matched
            if gold == base and gold != seg:
                totals["changed"] += 1
                totals["changed places"] += places(gold, seg)
                changed.append((sentence, spaced))
            if gold != seg:
                totals["skipped"] += 1
                continue
            base_bounds = aligned(gold, base, base_bounds)
            letter_jgst, jgst_bounds = jgst_skeleton(jgst.project(jgst.to_jgst(aksara, traditional), spaced))
            jgst_bounds = aligned(gold, letter_jgst, jgst_bounds)
            totals["jgst found"] += len(want & jgst_bounds)
            totals["jgst false"] += len(jgst_bounds - want)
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
        print(f"    all {totals['all']} sentences, aligned: {totals['all found']} of "
              f"{totals['all boundaries']} boundaries found, {totals['all false']} false")
        print(f"    JGST: {totals['jgst found']} ({100 * totals['jgst found'] / b:.0f}%), "
              f"{totals['jgst false']} false")
        print(f"    letters: of {totals['all']} sentences, {totals['transform letters']} come back "
              f"with their letters from the transform, {totals['segmented letters']} from the "
              f"segmenter; it changed letters the transform had right in {totals['changed']} "
              f"({totals['changed places']} places)")
        t = totals["taling"] or 1
        print(f"    taling: {totals['taling']} that the sentence writes é or è; "
              f"{totals['taling agree']} ({100 * totals['taling agree'] / t:.0f}%) as written "
              f"(é read é {totals['taling éé']}, è read è {totals['taling èè']}, "
              f"è read é {totals['taling èé']}, é read è {totals['taling éè']})")
        for sentence, spaced in (wrong + changed)[:show]:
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
        spaced = segment_aksara(to_aksara(written))
        seg, seg_bounds = skeleton(spaced)
        totals["sentences"] += 1
        twice = len(skeleton(written)[0]) - len(gold)
        totals["doubled"] += twice
        ops = difflib.SequenceMatcher(None, gold, seg, autojunk=False).get_opcodes()
        # letters added just after the same letters: a consonant kept twice
        kept = sum(j2 - j1 for op, i1, i2, j1, j2 in ops
                   if op == "insert" and seg[j1:j2] == seg[j1 - (j2 - j1) : j1])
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
    print(f"  Simplified, KAJ: {totals['sentences']} sentences, "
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
