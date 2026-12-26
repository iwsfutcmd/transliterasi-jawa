"""Lists the words this writes with a swara at the start, and the dictionary words it holds back
from one, for review by eye.

    python tools/swara_candidates.py [--min N] > swara.tsv

For each word of the Latin sources (`katantra/words/jv/wikimedia.tsv`, `katantra/words/jv/leipzig.tsv`, `katantra/words/jv/rw.txt`) that
starts with a vowel and occurs at least N times (default 20), or that the aksara texts write: how
the Simplified aksara begins (`swara` or `ha`) and why:

- `texts`: the aksara texts give it swara (`annotate.learned`: two thirds of their spellings, and
  three quarters for a word or root of Robson & Wibisono's);
- `held back`: a word or root of Robson & Wibisono's that the texts write mostly with swara, but
  not by three quarters (*urang*): it keeps ha;
- `rule`: no clear word from the texts, and not Javanese (not Robson & Wibisono's, nor derived
  from one of their roots, nor known to the affix rules): a loan or a name, with swara
  (`annotate.initial_swara`).

Words with ha for any other reason (Javanese, or the texts' ha) are left out. Then the texts'
spellings with swara and with ha, whether Robson & Wibisono have the word (`word`) or its root
(`root`), how often the Latin sources write it, and its Simplified aksara. Sorted by reason, then
with ICU collation. The owner's corrections go in `katantra/words/jv/marks_override.tsv` (the word, then `-`
for no mark, or the JGST to use).
"""

from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

import icu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import andhahan, annotate  # noqa: E402
from transliterasi_jawa.normalize import spellings as latin_spellings  # noqa: E402

SWARA = set("ꦄꦅꦆꦇꦈꦉꦊꦋꦌꦍꦎ")


def texts(k: str) -> tuple[int, int]:
    """How often the aksara texts write the word with a swara at the start, and with anything
    else (ha)."""
    found = annotate.spellings().get(k, {})
    bare = sum(n for j, n in found.items()
               if annotate.VOWEL.match(unicodedata.normalize("NFD", j)[:1]))
    return bare, sum(found.values()) - bare


def rows(minimum: int) -> list[dict]:
    latin = latin_spellings()
    rw = andhahan.rw_words()
    out = []
    for k in sorted(set(latin) | set(annotate.spellings())):
        if k[:1] not in "aiueo" or len(k) < annotate.MIN_LETTERS:
            continue
        s = latin.get(k)
        count = s.total if s else 0
        swara, ha = texts(k)
        if count < minimum and not swara + ha:
            continue
        word = (s.best() or max(s.counts, key=s.counts.get)) if s and s.counts else k
        aksara = annotate.to_aksara(word)
        learned = annotate.marked(word)
        if aksara[:1] in SWARA:
            why = "texts" if learned and annotate.VOWEL.match(learned) else "rule"
        elif swara > ha and swara >= annotate.MIN_COUNT and annotate.native(k) \
                and k not in annotate.overrides():
            why = "held back"
        else:
            continue
        own = "word" if k in rw else "root" if annotate.native(k) else ""
        out.append({"word": word, "written": "swara" if aksara[:1] in SWARA else "ha", "why": why,
                    "swara": swara, "ha": ha, "rw": own, "count": count, "aksara": aksara})
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    order = ["held back", "texts", "rule"]
    out.sort(key=lambda r: (order.index(r["why"]), collator.getSortKey(r["word"])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=20)
    args = ap.parse_args()
    out = rows(args.min)
    print("word\twritten\twhy\ttexts swara\ttexts ha\tR&W\tLatin\taksara")
    for r in out:
        print("\t".join(str(r[c]) for c in
                        ("word", "written", "why", "swara", "ha", "rw", "count", "aksara")))
    print(f"{len(out)} words", file=sys.stderr)


if __name__ == "__main__":
    main()
