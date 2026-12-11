"""Measures the normalizer: standard text is spelled the ways people write, and normalized back.

    python tools/evaluate_normalize.py [--show N] [FILE …]   (default: data/eval/wikipedia.txt)

Each sentence is normalized as it is written, which should change little, and spelled three
ways:

- **accents**: é and è written e (*dhèwèké* → *dheweke*);
- **final -o**: that, and a in a final open syllable written o, with an a before it (*kanca* →
  *konco*, *lunga* → *lungo*, *segara* → *segoro*);
- **old**: that, and the pre-1972 spelling (j c ny y kh u → dj tj nj j ch oe).

The sentences are not all standard themselves: Wikipedia writes *dening* beside *déning*, and
*sego* now and then. So what the normalizer gives is compared with the sentence's own word as
one of:

- *same*: the sentence's word, as it was (for a respelled word: restored);
- *left*: as respelled, unchanged (no harm, but no help);
- *accents added*: the same letters, with accents the sentence's word has none of (*dening* →
  *déning*): the standard spelling, unless the dictionary is wrong;
- *accents differ*: the same letters, other accents (*akéh*, *akèh*): one of the two disagrees
  with the dictionary;
- *letters*: other letters. Where the sentence's word was standard, an error; where it was not
  (*sego* → *sega*), a correction. `--show` prints them to tell.

Capitalized words inside a sentence (names) are not counted.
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
from transliterasi_jawa.normalize import WORD, normalize  # noqa: E402

CONSONANT = "[b-df-hj-np-tv-z]"


def no_accents(word: str) -> str:
    return word.replace("é", "e").replace("è", "e").replace("É", "E").replace("È", "E")


def final_o(word: str) -> str:
    m = re.fullmatch(f"(.*?)(a)({CONSONANT}+)a", word)
    if m:
        return m.group(1) + "o" + m.group(3) + "o"
    m = re.fullmatch(f"(.*{CONSONANT}|)a", word) if len(word) > 1 else None
    return m.group(1) + "o" if m else word


def old(word: str) -> str:
    """The pre-1972 spelling: j c y (ny) kh u → dj tj j (nj) ch oe."""
    table = {"j": "dj", "c": "tj", "y": "j", "u": "oe"}
    return "".join(table.get(c, c) for c in word.replace("kh", "ch"))


SPELLINGS = {
    "as written": lambda w: w,
    "accents": no_accents,
    "final -o": lambda w: final_o(no_accents(w)),
    "old": lambda w: old(no_accents(w)),
}


def respell(sentence: str, how) -> tuple[str, list[tuple[str, str]]]:
    """The sentence spelled `how`, and its words as (gold, spelled), names left out."""
    pairs, out, at = [], [], 0
    for m in WORD.finditer(sentence):
        w = m.group()
        before = sentence[: m.start()].rstrip()
        name = w[0].isupper() and before and before[-1] not in ".!?:"
        spelled = w if name else recase(how(w.lower()), w)
        out += [sentence[at: m.start()], spelled]
        at = m.end()
        if not name:
            pairs.append((w, spelled))
    return "".join(out) + sentence[at:], pairs


def recase(word: str, like: str) -> str:
    return word[:1].upper() + word[1:] if like[:1].isupper() else word


KINDS = ("same", "left", "accents added", "accents differ", "letters")


def kind(gold: str, spelled: str, got: str) -> str:
    if got == gold:
        return "same"
    if got == spelled:
        return "left"
    if key(got) == key(gold):
        return "accents added" if no_accents(gold) == gold else "accents differ"
    return "letters"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", type=Path, default=[ROOT / "data/eval/wikipedia.txt"])
    ap.add_argument("--show", type=int, default=0, help="print up to N words changed in letters")
    args = ap.parse_args()
    for f in args.files:
        sentences = [s for s in f.read_text().splitlines() if s.strip()]
        print(f.name)
        for name, how in SPELLINGS.items():
            n = {"respelled": collections.Counter(), "unchanged": collections.Counter()}
            shown = 0
            for sentence in sentences:
                spelled, pairs = respell(sentence, how)
                back = [m.group() for m in WORD.finditer(normalize(spelled))]
                given = [m.group() for m in WORD.finditer(spelled)]
                if len(back) != len(given):
                    continue
                j = 0
                for g_word, got in zip(given, back):
                    if j < len(pairs) and g_word == pairs[j][1]:
                        gold, sp = pairs[j]
                        j += 1
                        group = "respelled" if sp != gold else "unchanged"
                        k = kind(gold, sp, got)
                        n[group][k] += 1
                        if k == "letters" and shown < args.show:
                            shown += 1
                            print(f"    {group}: {gold} → {sp} → {got}")
            print(f"  {name}:")
            for group, c in n.items():
                total = sum(c.values()) or 1
                parts = ", ".join(f"{k} {c[k]} ({c[k] / total:.1%})" for k in KINDS
                                  if k != "left" or group == "respelled")
                print(f"    {group} {sum(c.values())}: {parts}")


if __name__ == "__main__":
    main()
