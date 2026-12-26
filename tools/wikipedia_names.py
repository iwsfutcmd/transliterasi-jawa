"""katantra/words/jv/names_wikipedia.tsv: names as Javanese Wikipedia spells them where Latin writes o for [ɔ].

    python tools/wikipedia_names.py jvwiki-….xml.bz2

Javanese Wikipedia titles its articles in PUJL and redirects the Indonesian spelling to them
(*Banjarejo, Blora* → *Banjareja, Blora*; *Bojonegoro* → *Bajanegara*), and an article's lead
often gives its name in aksara (*Joko Widodo* … ꦗꦏꦮꦶꦢꦢ). Where a capitalized word differs from
its PUJL only by o for a (and the old spelling: dj tj oe), the pair is kept: the word, and the
word as the redirect's target or the aksara writes it, with its accents (*Ampeldento*:
*Ampèldenta*). A word left out:

- one Wikipedia spells two ways (*Bojonegoro*: *Bajanegara*, *Bojanegara*);
- one the aksara texts (katantra/words/jv/aksara.tsv) write with o, unless they write the a A_SHARE times as
  often (*Slendro*, *Trowulan*);
- one Robson & Wibisono list with o: a word in its own right (*Semono*, *Roro*).

`annotate.pronounced` takes these after the aksara texts and before Latin counts: so *Tobo* is
*Taba*, not *Toba* for Lake Toba's count. From text under CC BY-SA 4.0 (Wikipedia); shared under
the same licence.
"""

from __future__ import annotations

import argparse
import bz2
import html
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import icu

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import transliterasi_jawa  # noqa: E402
from transliterasi_jawa import annotate  # noqa: E402
from transliterasi_jawa.lexicon import WORDS, key  # noqa: E402

AKSARA = "ꦀ-꧟"
WORD = re.compile(r"[^\W\d_]+")
PAGE = re.compile(r"<title>(.*?)</title>.*?<ns>(\d+)</ns>(.*?)</page>", re.S)
LEAD = re.compile(r"'''([^'\n]{2,80})'''[^\n]{0,250}?([" + AKSARA + r"][" + AKSARA + r"\u200b-\u200d ]*)")
LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")


def old(word: str) -> str:
    """The 1972 spelling of dj tj oe."""
    return re.sub(r"(?i)oe", "u", re.sub(r"(?i)tj", "c", re.sub(r"(?i)dj", "j", word)))


def letters(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if c.isascii() and c.isalpha())


def o_for_a(written: str, standard: str) -> bool:
    """Whether a word's letters differ from the standard's only by o for a, somewhere."""
    a, b = letters(old(written)), letters(standard)
    return a != b and len(a) == len(b) and all(x == y or (x, y) == ("o", "a") for x, y in zip(a, b))


def pairs(dump: Path):
    """(word, standard, where) from redirects and leads, for each word that differs by o for a."""
    buf: list[str] = []
    with bz2.open(dump, "rt") as f:
        for line in f:
            buf.append(line)
            if "</page>" not in line:
                continue
            m = PAGE.search("".join(buf))
            buf = []
            if not m or m.group(2) != "0":
                continue
            title = html.unescape(m.group(1))
            redirect = re.search(r'<redirect title="([^"]*)"', m.group(3))
            if redirect:
                # the target may put a word in front (Kabupatèn, Kutha): align from the end
                written = WORD.findall(title)
                standard = WORD.findall(html.unescape(redirect.group(1)))[-len(written):]
                if len(standard) == len(written) and all(
                        letters(old(w)) == letters(s) or o_for_a(w, s) for w, s in zip(written, standard)):
                    for w, s in zip(written, standard):
                        if o_for_a(w, s) and w[:1].isupper():
                            yield w, s, title
                continue
            text = html.unescape(m.group(3).split(">", 1)[-1])[:3000]
            lead = LEAD.search(text)
            if not lead or re.search(f"[{AKSARA}]", lead.group(1)):
                continue
            written = WORD.findall(LINK.sub(r"\1", lead.group(1)))
            said = letters(transliterasi_jawa.transliterate(re.sub("[\u200b-\u200d]", "", lead.group(2))))
            if letters("".join(old(w) for w in written)) == said or not o_for_a("".join(written), said):
                continue
            at = 0
            for w in written:
                n = len(letters(old(w)))
                s = said[at: at + n]
                at += n
                if s != letters(old(w)) and w[:1].isupper():
                    yield w, s[:1].upper() + s[1:], title


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dump", type=Path)
    ap.add_argument("--out", type=Path, default=WORDS / "names_wikipedia.tsv")
    args = ap.parse_args()
    found: dict[str, set[str]] = defaultdict(set)
    for w, s, _ in pairs(args.dump):
        found[w].add(unicodedata.normalize("NFC", s))
    rw = {key(w) for w in (WORDS / "rw.txt").read_text().splitlines()}
    kept: dict[str, str] = {}
    dropped = defaultdict(list)
    for w, standard in found.items():
        if len({letters(s) for s in standard}) > 1:
            dropped["two ways"].append(w)
            continue
        s = sorted(standard, key=len)[-1]  # with accents, where one has them
        o, a = letters(old(w)), letters(s)
        if key(old(w)) in rw:
            dropped["a word with o"].append(w)
        elif annotate.aksara_count(o) and annotate.aksara_count(a) < annotate.A_SHARE * annotate.aksara_count(o):
            dropped["aksara with o"].append(w)
        else:
            kept[w] = s
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    lines = [f"{w}\t{kept[w]}\n" for w in sorted(kept, key=collator.getSortKey)]
    args.out.write_text("".join(lines))
    print(f"{len(lines)} names to {args.out}", file=sys.stderr)
    for why, words in dropped.items():
        print(f"left out ({why}): {len(words)}: {' '.join(sorted(words, key=collator.getSortKey))}",
              file=sys.stderr)


if __name__ == "__main__":
    main()
