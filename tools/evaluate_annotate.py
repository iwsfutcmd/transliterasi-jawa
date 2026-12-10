"""Measures the marks annotate.py adds (murda, mahaprana, dirgha, swara) on held-out aksara text.

    python tools/evaluate_annotate.py <held-out file from aksara_spellings.py --held> [--show N]

For each word of the held-out pages that the lexicon knows (as for the table it is measured
against: the segmenter leaves runs it cannot split) and whose spelling is the rules' spelling but for marks
(`annotate.merge`), the marks the page gives it are compared with those annotate.py gives it,
in Traditional spelling:

- *right*: the same marks (none where the page has none, the same where it has some);
- *missed*: the page has marks, annotate.py gives none (no harm, but no help);
- *false*: annotate.py gives marks the page does not have.
"""

from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import annotate  # noqa: E402
from transliterasi_jawa.lexicon import default as default_lexicon  # noqa: E402
from transliterasi_jawa.transforms import TO_JGST, run  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("held", type=Path)
    ap.add_argument("--show", type=int, default=0)
    args = ap.parse_args()
    n: collections.Counter = collections.Counter()
    shown: collections.Counter = collections.Counter()
    lexicon = default_lexicon()
    for line in args.held.read_text().splitlines():
        pujl, jgst, count = line.split("\t")
        count = int(count)
        entry = lexicon.get(annotate.key(pujl))
        if len(annotate.key(pujl)) < annotate.MIN_LETTERS or not entry or entry.count < 3:
            continue
        default = run(TO_JGST, pujl)
        truth = annotate.merge(default, jgst)
        if truth is None:
            continue
        given = annotate.marked(pujl) or default
        marks = truth != default
        if given == truth:
            kind = "right, marked" if marks else "right, none"
        elif given == default:
            kind = "missed"
        else:
            kind = "false"
        n[kind] += count
        if kind in ("false", "missed") and shown[kind] < args.show:
            shown[kind] += 1
            print(f"  {kind}: {pujl}: page {truth}, given {given}")
    total = sum(n.values())
    given = n["right, marked"] + n["false"]
    on_page = n["right, marked"] + n["missed"]
    print(f"{total} words, {on_page} with marks on the page: right "
          f"{n['right, none'] + n['right, marked']} ({(n['right, none'] + n['right, marked']) / total:.1%}); "
          f"missed {n['missed']} ({n['missed'] / total:.1%}); false {n['false']} "
          f"({n['false'] / total:.2%}). Of the {given} words given marks, the page has them on "
          f"{n['right, marked'] / max(given, 1):.0%}; of the {on_page} words with marks on the "
          f"page, they are given to {n['right, marked'] / max(on_page, 1):.0%}.")


if __name__ == "__main__":
    main()
