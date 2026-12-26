"""How standard a text's Latin spelling is: the checks every new source goes through.

    python tools/orthography.py report <name>=<file>…   (one text per line, or `\\0` lines between)

Sources other than Robson & Wibisono may not write the standard Latin orthography (PUJL), and
counting them as they are would put a second spelling of common words in the lexicon. Four
things are checked:

- **final -o**: an open-syllable *a* written as it sounds, *o* (*opo*, *lungo*, *konco* for
  *apa*, *lunga*, *kanca*). Checked on pairs whose -o form is no standard word.
- **old spelling**: the pre-1972 *dj*, *tj*, *oe* (*djawa*, *tjara*, *boekoe*).
- **Indonesian**: Indonesian function words against Javanese ones.
- **accents**: whether *é* and *è* are written (*dhèwèké* or *dheweke*). Not a reason to leave a
  text out, since the lexicon's keys fold accents, but a text without them says nothing about
  which of *é*, *è* and *e* a word has.

`Profile.verdict()` says why a text should not be counted, or `None` if it may be.
"""

from __future__ import annotations

import argparse
import collections
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[\u0300-\u036f]|['\u2019\u02bc-](?=[^\W\d_]))*")

# Standard word with final -a, and its spelling with -o. The -o forms are no standard words:
# loro ("two"), ngono ("like that", beside ngana and ngene) and moto ("motto") are, so they are
# not here.
FINAL_O = {
    "ana": "ono", "apa": "opo", "sapa": "sopo", "ngapa": "ngopo", "kula": "kulo",
    "lunga": "lungo", "sega": "sego", "kanca": "konco", "rasa": "roso", "kaya": "koyo",
    "saka": "soko", "liya": "liyo", "mangga": "monggo", "nggawa": "nggowo",
    "crita": "crito", "tuwa": "tuwo", "dawa": "dowo", "rumangsa": "rumongso", "ngapura": "ngapuro",
    "sira": "siro", "jaga": "jogo", "rega": "rego", "sepira": "sepiro", "nyata": "nyoto",
    "dina": "dino", "lara": "loro_", "tresna": "tresno", "rupa": "rupo", "sapa": "sopo",
}
FINAL_O = {a: o for a, o in FINAL_O.items() if not o.endswith("_")}
NONSTANDARD_O = {o: a for a, o in FINAL_O.items()}

OLD = re.compile(r"dj|tj|oe")
OLD_TO_NEW = (("dj", "j"), ("tj", "c"), ("oe", "u"))
RW = Path(__file__).resolve().parents[1] / "katantra/words/jv/rw.txt"
_standard: frozenset[str] | None = None


def old_spelling(word: str) -> bool:
    """dj, tj or oe in a word whose 1972 spelling is in Robson & Wibisono: not in names such as
    Soekarno, which keep the old spelling, nor in English (Boeing)."""
    global _standard
    if not OLD.search(word):
        return False
    if _standard is None:
        _standard = frozenset(w.lower() for w in RW.read_text().splitlines())
    new = word
    for old, repl in OLD_TO_NEW:
        new = new.replace(old, repl)
    return len(new) >= 3 and new in _standard and word not in _standard

JAVANESE = frozenset(
    "lan ing sing kang iku iki ora wis uga karo saka dening menyang kanggo ana amarga marang "
    "yaiku yakuwi kuwi utawa nanging banjur isih dadi ugi ingkang punika menika boten "
    "sampun kaliyan wonten dhateng inggih saking utawi dados saged badhe kados mawi".split()
)
INDONESIAN = frozenset(
    "yang dan dengan tidak ini itu adalah untuk dari akan juga tersebut oleh sudah "
    "karena mereka bahwa atau tetapi telah seperti".split()
)  # not pada, kita, bakal, saat: Javanese words too
ENGLISH = frozenset("the and of to is that with for are was this from".split())

# Common words written with é or è in the standard spelling.
ACCENTED = frozenset(
    "dheweke kene kowe dene dewe sawise sore akeh kabeh kepengin endi esuk gedhe rene "
    "liyane omahe ngene kae".split()
)


def bare(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word)
                   if not unicodedata.combining(c))


@dataclass
class Profile:
    """What a text's words say about its spelling."""

    words: int = 0
    final_a: int = 0
    final_o: int = 0
    old: int = 0
    javanese: int = 0
    indonesian: int = 0
    english: int = 0
    accented: int = 0
    unaccented: int = 0
    examples: collections.Counter[str] = field(default_factory=collections.Counter)

    @classmethod
    def of(cls, text: str) -> "Profile":
        p = cls()
        p.add(m.group().lower() for m in WORD.finditer(unicodedata.normalize("NFC", text)))
        return p

    def add(self, words) -> None:
        for word in words:
            self.words += 1
            if word in FINAL_O:
                self.final_a += 1
            elif word in NONSTANDARD_O:
                self.final_o += 1
                self.examples[word] += 1
            if old_spelling(word):
                self.old += 1
                self.examples[word] += 1
            if word in JAVANESE:
                self.javanese += 1
            elif word in INDONESIAN:
                self.indonesian += 1
            elif word in ENGLISH:
                self.english += 1
            if bare(word) in ACCENTED:
                if word in ACCENTED:
                    self.unaccented += 1
                else:
                    self.accented += 1

    def __iadd__(self, other: "Profile") -> "Profile":
        for name in ("words", "final_a", "final_o", "old", "javanese", "indonesian", "english",
                     "accented", "unaccented"):
            setattr(self, name, getattr(self, name) + getattr(other, name))
        self.examples.update(other.examples)
        return self

    def language(self, strict: bool = False) -> str | None:
        """Why the text is not taken for Javanese, or None. A line of a Wikimedia article is,
        unless it has more Indonesian or English function words than Javanese ones. A `strict`
        text (a sentence from a web crawl, where most text is in other languages) needs two
        Javanese function words, or one in a sentence under eight words, and no Indonesian."""
        if strict:
            if self.indonesian or self.english > self.javanese:
                return "indonesian" if self.indonesian else "english"
            if self.javanese < (1 if self.words < 8 else 2):
                return "no javanese"
        elif self.indonesian > self.javanese or self.english > self.javanese:
            return "indonesian" if self.indonesian > self.english else "english"
        return None

    def spelling(self, strict: bool = False) -> str | None:
        """What is nonstandard in the text's spelling, whatever its language, or None. One word
        is evidence enough in a `strict` text (a sentence), but not in an article or a website,
        where it is likelier a name (the village of Soko, Raden Adjeng)."""
        least = 1 if strict else 2
        if self.final_o >= least and self.final_o >= self.final_a / 2:
            return "final -o"
        if self.old >= least + 1 and self.old >= self.words / 200:
            return "old spelling"
        return None

    def verdict(self, strict: bool = False) -> str | None:
        """Why the text should not be counted, or None."""
        return self.language(strict) or self.spelling(strict)

    def rates(self) -> dict[str, float]:
        def share(a: int, b: int) -> float:
            return a / (a + b) if a + b else float("nan")
        return {
            "final -o": share(self.final_o, self.final_a),
            "old spelling": self.old / self.words if self.words else float("nan"),
            "indonesian": share(self.indonesian, self.javanese),
        "english": share(self.english, self.javanese),
            "accents": share(self.accented, self.unaccented),
        }


def texts(path: Path):
    """A file's texts: `\\0` lines between them, else one per line (Leipzig: id, tab, text)."""
    raw = path.read_text()
    parts = raw.split("\n\x00\n") if "\n\x00\n" in raw else raw.splitlines()
    for part in parts:
        yield part.split("\t", 1)[-1] if re.match(r"\d+\t", part) else part


def report(sources: list[str]) -> None:
    """name=file, or name:strict=file for a web crawl."""
    print("| Source | Texts | Words | final -o | old spelling | Indonesian | accents | kept | left out |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for source in sources:
        name, _, path = source.partition("=")
        name, _, strict = name.partition(":")
        total, kept, why = Profile(), Profile(), collections.Counter()
        n = 0
        for text in texts(Path(path)):
            p = Profile.of(text)
            n += 1
            total += p
            # An article is left out for its spelling only; its lines for their language.
            v = p.verdict(strict=True) if strict else p.spelling()
            why[v or "kept"] += 1
            if v is None:
                kept += p
        r = total.rates()
        out = ", ".join(f"{k} {v}" for k, v in why.most_common() if k != "kept")
        print(f"| {name} | {n} | {total.words} | {r['final -o']:.1%} | {r['old spelling']:.2%} "
              f"| {r['indonesian']:.1%} | {r['accents']:.1%} | {why['kept']} ({kept.words} words) "
              f"| {out} |")
        print(f"  final -o and old forms: {total.examples.most_common(12)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("report")
    rp.add_argument("sources", nargs="+", help="name=file")
    args = ap.parse_args()
    report(args.sources)


if __name__ == "__main__":
    main()
