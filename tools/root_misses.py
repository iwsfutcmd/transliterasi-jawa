"""Where the doubling rules miss a root: a standing benchmark for `andhahan.from_rules`.

    python tools/root_misses.py [--show N] [--kind KIND]

The aksara texts (`katantra/words/jv/aksara.tsv`) double a consonant before a suffix in many words, without
knowing any rule: for each word they write with a doubled consonant in a third of its spellings
or more (and 3 times or more), this asks whether the rules, which see only the Latin, double it
there too. Where they do not, the root was not found, or the texts follow a habit KAJ does not.
Each miss is put in one kind, by its letters (a rough guide, not a parse):

- `n of -né after a vowel`: KAJ writes it once (p. 45: *regané*); the texts often double it.
- `before -ing`: KAJ does not double before -ing; the texts do (*salebetting*).
- `inside a word`: the older books double a consonant in a root too (*tannah*, *mannéh*,
  *dinna*: a word Robson & Wibisono list whole that no prefix or infix starts).
- `R&W word, -a or -i`: a word Robson & Wibisono list whole that a prefix, a nasal or an infix
  may start, which the rules leave alone where its root is not known (*netepi*) or the suffix
  is -a (*kalima*, *kusuma*: loans and plain words more often than ka- or a nasal and -a).
- `reduplicated prefix`: Ce- before a root that starts with C (*be-bareng-an*).
- `other`: prefix stacks, sound changes, names, loans.

The first three are not roots to find. Also counted: words the rules double where the texts write
them 10 times or more and never so (`andhahan.ruled_out`), the false doublings a change may add.
Weighted by Wikimedia occurrences.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import andhahan  # noqa: E402
from transliterasi_jawa.normalize import spellings  # noqa: E402

VOWELS = andhahan.VOWELS
KINDS = ["n of -né after a vowel", "before -ing", "inside a word", "R&W word, -a or -i",
         "reduplicated prefix", "other"]
REDUPLICATED = re.compile(r"^(ng|ny|dh|th|[bcdgjklmnprstwy])e\1")


def kind(k: str, at: int, letter: str) -> str:
    rest = k[at:]
    if letter == "n" and rest in ("e", "ipun") and k[at - 2 : at - 1] in tuple(VOWELS):
        return KINDS[0]
    if rest.startswith("ing"):
        return KINDS[1]
    if not andhahan.REST.fullmatch(rest):
        return KINDS[2]
    if k in andhahan.rw_words() and rest in ("a", "i"):
        if not any((prefix or written != root) and sum(c in VOWELS for c in root) >= 2
                   for prefix, root, written, *_ in andhahan.analyses(k)):
            return KINDS[2]  # a bare root, its -a or -i its own: dina, geni
        return KINDS[3]
    if REDUPLICATED.match(k):
        return KINDS[4]
    return KINDS[5]


def measure():
    counts = spellings()
    agree, misses, false = [], defaultdict(list), []
    for k, (total, letters) in andhahan.texts().items():
        s = counts.get(k)
        n = s.total if s else 0
        ruled = {w for w in andhahan.from_rules(k) or [] if w[1] not in "hyw"}
        false += [(n, k, w) for w in ruled if andhahan.ruled_out(k, w)]
        doubled = {w for w, m in letters.items() if w[1] not in "hyw" and m >= andhahan.MIN_COUNT
                   and m >= andhahan.SHARE * total}
        if not doubled:
            continue
        missed = doubled - ruled
        if not missed:
            agree.append((n, k))
            continue
        at, letter = max(missed)
        misses[kind(k, at, letter)].append((n, k, sorted(missed)))
    return agree, misses, false


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", type=int, default=10)
    ap.add_argument("--kind", choices=KINDS)
    args = ap.parse_args()
    agree, misses, false = measure()
    print(f"texts double, rules agree: {len(agree)} words, {sum(n for n, _ in agree)} occurrences")
    print(f"rules double where the texts never do: {len(false)} words, "
          f"{sum(n for n, *_ in false)} occurrences")
    for name in KINDS:
        rows = sorted(misses[name], reverse=True)
        if args.kind and name != args.kind:
            continue
        print(f"rules miss, {name}: {len(rows)} words, {sum(n for n, *_ in rows)} occurrences")
        for n, k, where in rows[: args.show]:
            print(f"  {n}\t{k}\t" + " ".join(f"{c}@{at}" for at, c in where))
    if args.show and false and not args.kind:
        print("rules double where the texts never do:")
        for n, k, (at, c) in sorted(false, reverse=True)[: args.show]:
            print(f"  {n}\t{k}\t{c}@{at}")


if __name__ == "__main__":
    main()
