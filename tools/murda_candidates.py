"""Lists the words the aksara texts write with murda, as candidates for `katantra/words/jv/murda.tsv`.

    python tools/murda_candidates.py [--min N] > candidates.tsv

For each word of `katantra/words/jv/aksara.tsv` that the texts write with a murda letter (ꦟ ꦑ ꦡ ꦯ ꦦ ꦘ ꦓ ꦨ ꦖ ꦙ
ꦬ) at least N times (default 3): how often they write it, how often with murda, and which of
the two kinds of `katantra/words/jv/murda.tsv` their commonest murda spelling follows: `revered`, every letter
that has a murda (KAJ p. 5, e: ꦦꦑꦸꦨꦸꦮꦟ), or `name`, the first such letter only (p. 4, d:
ꦦꦏꦸꦧꦸꦮꦤ); `partly revered` where two or more of its murda are some of revered's (the texts
leave a closing letter plain: ꦯꦶꦟꦸꦲꦸꦤ꧀), and `other` where it follows none (one murda, not the
first: ꦲꦂꦗꦸꦟ *Arjuna*). Then what each kind would write in Traditional aksara, whether the word
is one of Robson & Wibisono's (a common word, then, whose murda the texts give it as a title or
in honour: *gusti*), and a proposal: the texts' kind where more than half
of their spellings have murda. The owner decides; the list is for review, sorted by proposal and
then with ICU collation. Not counted, as conventions of the older books rather than honour: na
murda before dha or tha (ꦕꦟ꧀ꦝꦶ *candhi*, ꦏꦟ꧀ꦛꦶ *kanthi*), and ta murda ꦡ where the word has th.
Murda that stand for Sanskrit sounds (ꦨꦸꦩꦶ *bumi*) are counted; Traditional output learns them
from the texts word by word (annotate.py), whatever this list says.
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

import icu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import andhahan  # noqa: E402
from transliterasi_jawa.lexicon import WORDS  # noqa: E402
from transliterasi_jawa.transforms import JGST_TO_AKSARA, run, to_aksara  # noqa: E402

MURDA = set("ꦟꦑꦡꦯꦦꦘꦓꦨꦖꦙꦬ")
CLUSTER = re.compile("ꦟ(?=꧀[ꦝꦛꦣꦡ])")  # na murda before dha or tha: the older books' nd, nth


def murda(aksara: str, latin: str) -> str:
    """The murda letters of `aksara` that may be for honour, in order."""
    aksara = CLUSTER.sub("", aksara)
    return "".join(c for c in aksara if c in MURDA and not (c == "ꦡ" and "th" in latin))


def within(part: str, whole: str) -> bool:
    """Whether `part` is `whole` with some letters left out."""
    it = iter(whole)
    return all(c in it for c in part)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=3, help="list words written with murda this often")
    args = ap.parse_args()
    spellings: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for line in (WORDS / "aksara.tsv").read_text(encoding="utf-8").splitlines():
        latin, jgst, n = line.split("\t")
        spellings[latin][run(JGST_TO_AKSARA, jgst)] += int(n)
    rw = andhahan.rw_words()
    rows = []
    for latin, written in spellings.items():
        with_murda = collections.Counter({a: n for a, n in written.items() if murda(a, latin)})
        if sum(with_murda.values()) < args.min:
            continue
        word = latin[:1].upper() + latin[1:]
        revered, name = to_aksara("ʺ" + word, True), to_aksara("ʹ" + word, True)
        best = with_murda.most_common(1)[0][0]
        r, m, b = murda(revered, latin), murda(name, latin), murda(best, latin)
        kind = {r: "revered", m: "name"}.get(b)
        kind = kind or ("partly revered" if len(b) > 1 and within(b, r) else "other")
        if r == m == b:
            kind = "revered = name"  # one letter with a murda: either kind writes it
        total, marked = sum(written.values()), sum(with_murda.values())
        proposed = kind if marked * 2 > total and kind != "other" else ""
        if proposed == "partly revered":
            proposed = "revered"
        if proposed == "revered = name":
            proposed = "name"
        rows.append([word, str(total), str(marked), f"{100 * marked / total:.0f}%", kind, best,
                     revered, name, "yes" if latin in rw else "", proposed])
    collator = icu.Collator.createInstance(icu.Locale.getRoot())
    order = {"revered": 0, "partly revered": 1, "name": 2, "": 3}
    rows.sort(key=lambda r: (order[r[9]], collator.getSortKey(r[0])))
    print("\t".join(["word", "in the texts", "with murda", "share", "texts' kind", "texts' commonest murda",
                     "revered gives", "name gives", "Robson & Wibisono", "proposed"]))
    for r in rows:
        print("\t".join(r))


if __name__ == "__main__":
    main()
