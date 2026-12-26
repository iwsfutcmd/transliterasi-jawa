"""Lists every word annotate.py marks, with the evidence: for review by eye.

    python tools/list_marks.py [--json FILE]

Prints a TSV (word, marks, rules' JGST, marked JGST, texts with these marks, texts with none,
texts spelling it otherwise, Traditional aksara, Simplified aksara), sorted by kind of mark and
then with ICU collation. `--json` also writes the rows as JSON, for a review page.
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

import icu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import annotate  # noqa: E402
from transliterasi_jawa.normalize import spellings as latin_spellings  # noqa: E402
from transliterasi_jawa.transforms import TO_JGST, run  # noqa: E402

KINDS = {
    "swara": "swara", "a\u0304": "dirgha", "i\u0304": "dirgha", "u\u0304": "dirgha",
}


def kinds(default: str, best: str) -> list[str]:
    """What `best` adds to `default`: swara, and each murda, mahaprana or long letter."""
    d, b = annotate.letters(default), annotate.letters(best)
    out = []
    if len(d) > 1 and d[0] == "h" and annotate.VOWEL.match(d[1]) and b[:1] != ["h"]:
        out.append("swara")
        d = d[1:]
    cd, _ = annotate.canon(d)
    cb, _ = annotate.canon(b)
    for t, g in zip(cd, cb):
        if g != t and g in annotate.PLAIN:
            g = unicodedata.normalize("NFC", g)
            if g not in out:
                out.append(g)
    return out


def shown(k: str, aksara_pujl: str) -> str:
    """The word as Latin text mostly writes it: PUJL with accents, capitalized for a name."""
    s = latin_spellings().get(k)
    if s:
        if s.best():
            return s.best()
        if s.counts:
            return max(s.counts, key=s.counts.get)
    return aksara_pujl


def rows() -> list[dict]:
    pujl_of: dict[str, str] = {}
    for line in (annotate.WORDS / "aksara.tsv").read_text().splitlines():
        pujl_of.setdefault(annotate.key(line.split("\t")[0]), line.split("\t")[0])
    out = []
    for k, found in annotate.spellings().items():
        word = pujl_of[k]
        best = annotate.learned(word)
        if not best:
            continue
        default = unicodedata.normalize("NFC", run(TO_JGST, word.lower()))
        agree = none = other = 0
        for jgst, n in found.items():
            m = annotate.merge(default, jgst)
            if m is None:
                other += n
            elif m == best:
                agree += n
            elif m == default:
                none += n
            else:
                other += n
        latin = shown(k, word)
        out.append({
            "word": latin, "marks": kinds(default, best), "rules": default, "marked": best,
            "agree": agree, "none": none, "other": other,
            "traditional": annotate.to_aksara(latin, traditional=True),
            "simplified": annotate.to_aksara(latin),
        })
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    order = ["swara", "dirgha"]
    out.sort(key=lambda r: (order.index(KINDS.get(r["marks"][0], "murda"))
                            if KINDS.get(r["marks"][0], "murda") in order else 2,
                            collator.getSortKey(r["word"])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    out = rows()
    for r in out:
        print("\t".join([r["word"], " ".join(r["marks"]), r["rules"], r["marked"], str(r["agree"]),
                         str(r["none"]), str(r["other"]), r["traditional"], r["simplified"]]))
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(f"{len(out)} words", file=sys.stderr)


if __name__ == "__main__":
    main()
