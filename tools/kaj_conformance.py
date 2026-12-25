"""Latin to aksara against the examples of KAJ 2021, the Kongres Aksara Jawa I rules.

    python tools/kaj_conformance.py <examples.json> [--json OUT] [--show N]
    python tools/kaj_conformance.py <examples.json> --ours-only --show 20 --show-level "all aside"

The examples are the book's own: each word or phrase the rules give in aksara with its PUJL
Latin, in Simplified (BAB I and II, PDF pages 16-78) and Traditional (79-147). They are read off
the book's tables, checked against its page images and kept outside this repository. The JSON
report contains only scores, counts and script hashes. --show prints mismatches to the terminal.
Use --ours-only for an offline audit without downloading or running the comparison scripts.
A file is a JSON list of objects with "page", "system" ("S" or "T"), "pujl" and "aksara",
or the same objects one a line, after any lines starting with #. The
owner's copy is the note nabu/notes/aksara-jawa/kaj2021-examples.txt in the library's Drive
(fetch it with the bookshelf repo's relay client).

Each example's PUJL is written by this project (`latin_to_aksara`, in the example's system) and by
Benny Lin's transliterator (bennylin.github.io/transliterasijawa, run as compare_bennylin.py
runs it: kopas, which reads PUJL's e as pepet and é, è as taling; and ketik, its default, given
the word in its own spelling, ê for pepet and e for taling), and compared with the book:

- exact: the same code points in NFC, U+200B, U+2060 and U+FEFF aside (Benny Lin's writer puts
  U+200B between words; no page of aksara carries them);
- ZWNJ and ZWJ aside too (KAJ writes a comma after a consonant as pangkon, ZWNJ, comma);
- murda, mahaprana and swara read as the plain letter (`compare_bennylin.plain`);
- KAJ's nc, nj with na and a word-initial nasal cluster with ha read as older practice
  (`compare_bennylin.conventions_aside`), word by word;
- and every convention aside (`aksara_conventions.neutral`): what is left is substance.

And a table of conventions (`aksara_conventions.count`): how often the book and each system
take each side, by system.

Also the character error rate (edit distance in code points over the book's length), by system
and by chapter.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

from rapidfuzz.distance import Levenshtein

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
from aksara_conventions import count as conventions, neutral  # noqa: E402
from compare_bennylin import BennyLin, conventions_aside, fetch, ketik_spelling, plain  # noqa: E402
from transliterasi_jawa import latin_to_aksara  # noqa: E402

CHAPTERS = (  # PDF pages, from the book's headings
    ("S", 16, 50, "Simplified I: letters, marks, numbers, punctuation"),
    ("S", 51, 53, "Simplified II A: root words"),
    ("S", 54, 78, "Simplified II B: derived words, loans, names"),
    ("T", 79, 111, "Traditional I: letters, marks, numbers, punctuation"),
    ("T", 112, 114, "Traditional II A: root words"),
    ("T", 115, 147, "Traditional II B: derived words, loans, names"),
)
SPACING = "\u200b\u2060\ufeff"
JOINERS = "\u200c\u200d"
LEVELS = ("exact", "joiners aside", "plain letters", "conventions aside", "all aside")


def chapter(system: str, page: int) -> str:
    for s, a, b, name in CHAPTERS:
        if s == system and a <= page <= b:
            return name
    return f"{system}, other pages"


def levels(aksara: str) -> tuple[str, ...]:
    a = unicodedata.normalize("NFC", "".join(c for c in aksara if c not in SPACING))
    b = "".join(c for c in a if c not in JOINERS)
    return a, b, plain(b), " ".join(conventions_aside(w) for w in plain(b).split(" ")), neutral(b)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("examples", type=Path)
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache/transliterasi-jawa/bennylin")
    ap.add_argument("--json", type=Path, help="write the scores (no text from the book) here")
    ap.add_argument("--ours-only", action="store_true", help="skip the download and Node comparison")
    ap.add_argument("--show", type=int, default=0, help="print N mismatches per writer and system")
    ap.add_argument("--show-level", choices=LEVELS, default="conventions aside",
                    help="filter --show at this level (default: %(default)s)")
    args = ap.parse_args()
    show_index = LEVELS.index(args.show_level)
    text = args.examples.read_text("utf-8")
    if text.lstrip().startswith("["):
        rows = json.loads(text)
    else:
        rows = [json.loads(l) for l in text.splitlines() if l.strip() and not l.startswith("#")]
    versions = {}
    systems = {"ours": lambda r: latin_to_aksara(r["pujl"], r["system"] == "T")}
    if not args.ours_only:
        versions = fetch(args.cache)
        benny = BennyLin(args.cache)
        systems["Benny Lin (kopas)"] = lambda r: benny.to_aksara(r["pujl"], "kopas", "without")
        systems["Benny Lin (ketik)"] = lambda r: benny.to_aksara(
            ketik_spelling(r["pujl"]), "ketik", "without")
    stats: dict = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    shown: dict = collections.defaultdict(list)
    used: dict = collections.defaultdict(collections.Counter)
    for index, r in enumerate(rows, 1):
        gold = levels(r["aksara"])
        used["KAJ 2021, " + r["system"]].update(conventions(r["aksara"], r["pujl"]))
        groups = (("all", ""), ("system", r["system"]), ("chapter", chapter(r["system"], r["page"])))
        for name, f in systems.items():
            given = f(r)
            used[f"{name}, {r['system']}"].update(conventions(given, r["pujl"]))
            out = levels(given)
            for kind, group in groups:
                st = stats[name][f"{kind}: {group}" if group else kind]
                st["examples"] += 1
                st["chars"] += len(gold[0])
                st["edits"] += Levenshtein.distance(gold[0], out[0])
                for level, g, o in zip(LEVELS, gold, out):
                    st[level] += g == o
            if gold[show_index] != out[show_index] and len(shown[name, r["system"]]) < args.show:
                shown[name, r["system"]].append((index, r["page"], r["pujl"], gold[0], out[0]))
    result = {"bennylin sha256": versions, "examples": len(rows), "scores": {}}
    for name, groups in stats.items():
        print(f"\n== {name}")
        result["scores"][name] = {}
        for group, st in groups.items():
            n = st["examples"]
            result["scores"][name][group] = {**dict(st), "cer": st["edits"] / st["chars"]}
            cells = "  ".join(f"{level} {100 * st[level] / n:5.1f}%" for level in LEVELS)
            print(f"  {group:<62} {n:4d}  {cells}  CER {100 * st['edits'] / st['chars']:5.1f}%")
    print("\nConventions (% of the times each could be used):")
    names = sorted(used, key=lambda n: (n[-1], n))
    print(" " * 48 + "".join(f"{n.replace('Benny Lin', 'BL')[:18]:>20}" for n in names))
    for c in sorted({k for v in used.values() for k in v if not k.endswith(" of")}):
        cells = [f"{100 * used[n][c] / used[n][c + ' of']:5.1f}% of {used[n][c + ' of']:<5}"
                 if used[n][c + " of"] else f"{'-':>18}" for n in names]
        print(f"{c:<48}" + "".join(f"{x:>20}" for x in cells))
    result["conventions"] = {n: dict(v) for n, v in used.items()}
    for (name, system), items in shown.items():
        print(f"\n-- {name}, {system}: mismatches ({args.show_level})")
        for index, page, pujl, gold, out in items:
            print(f"  #{index} p{page} {pujl}: book {gold}, given {out}")
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
