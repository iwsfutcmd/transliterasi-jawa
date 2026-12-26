"""How aksara texts spell words: each word's JGST spellings, from the Javanese Wikimedia dumps.

    python tools/aksara_spellings.py --out katantra/words/jv/aksara.tsv --held ~/aksara-held.tsv \\
        jvwikisource-….xml.bz2 jvwiki-….xml.bz2

Text in aksara (Wikisource's transcribed books and Bible, namespaces 0 and Page; Wikipedia's
aksara articles) is read into JGST, the letter-for-letter Latin of *Tata Tulis Aksara Jawa*
(jv-Latn-t-jv-java-m0-jgst), so that every aksara has its letter: murda (ḳ ṇ ṭh …), mahaprana,
dirgha (ā ī ū), swara (a vowel with no ha). The JGST is folded to PUJL's letters, keeping where
each came from, and split into words by the segmenter (`segment.py`); each word's JGST is then
the span of JGST it came from. A doubled consonant before a vowel is folded to one: old books
double a final consonant before a vowel-initial suffix or word (*kakintunnakěn*, *damělliŋ*,
that is *damel ing*), where PUJL does not.

Each row is a PUJL word, a JGST spelling of it, and how often that spelling was found, for words
the lexicon knows, found twice or more. One page in eight (by the MD5 of its text) is held out:
its words go to `--held`, in the same form, for `tools/evaluate_annotate.py`. From text under CC BY-SA 4.0 (Wikisource, Wikipedia);
shared under the same licence.
"""

from __future__ import annotations

import argparse
import bz2
import collections
import hashlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa.lexicon import default, key  # noqa: E402
from transliterasi_jawa.segment import default_segmenter  # noqa: E402
from transliterasi_jawa.transforms import transform  # noqa: E402

AKSARA_TO_JGST = "jv-Latn-t-jv-java-m0-jgst"
# Runs of aksara letters and signs; pada and digits (U+A9C1-A9CE, A9D0-A9DF) end a run.
RUN = re.compile("[\ua980-\ua9c0\ua9cf\u200c\u200d]+")
NAMESPACES = {"0", "250"}  # articles; Wikisource's Page: (transcribed book pages)

# JGST letters, decomposed (base letter and marks), in PUJL. One that is not here is a boundary.
FOLD = {
    "k": "k", "k\u0323": "k", "q": "q", "g": "g", "g\u0323": "g", "n\u0307": "ng", "c": "c",
    "c\u0323": "c", "j": "j", "j\u0323": "j", "n\u0303": "ny", "t\u0323": "th", "d\u0323": "dh",
    "n\u0323": "n", "t": "t", "d": "d", "n": "n", "p": "p", "p\u0323": "p", "b": "b",
    "b\u0323": "b", "m": "m", "y": "y", "r": "r", "r\u0331": "r", "l": "l", "w": "w",
    "s\u0301": "s", "s\u0323": "s", "s": "s", "h": "h", "r\u0301": "r", "y\u0309": "y",
    "a": "a", "a\u0304": "a", "i": "i", "i\u0304": "i", "u": "u", "u\u0304": "u",
    "e\u0301": "\u00e9", "e\u0300": "\u00e9", "\ua73d": "ai", "o": "o", "o\u0303": "o",
    "\ua737": "au", "\ua739": "au", "a\u0303": "au", "e\u030c": "e", "e": "e", "o\u0308": "eu",
    "r\u0323": "re", "l\u0323": "le", "r\u0307": "r", "r\u0323\u0304": "r", "\u014b": "ng",
    "h\u0323": "h", "m\u0323": "ng", "h\u0331": "kh", "g\u0307": "gh", "d\u0331": "dz",
    "z\u0323": "z", "t\u0331": "ts", "s\u030c": "sy", "s\u0324": "sh", "h\u0324": "h",
    "z": "z", "f": "f", "v": "v", "x": "x", "\u02bf": "", "/": "", "\u02c6": "",
}
VOWELS = set("aiueo\u00e9")


def tokens(jgst: str) -> list[tuple[int, str]]:
    """The JGST's letters (a base and its marks), with where each starts; th dh \u1e6dh \u1e0dh j\u00f1 are one
    letter each where the h or \u00f1 has no mark below."""
    s = unicodedata.normalize("NFD", jgst.lower())
    out: list[tuple[int, str]] = []
    i = 0
    while i < len(s):
        j = i + 1
        while j < len(s) and unicodedata.combining(s[j]):
            j += 1
        out.append((i, s[i:j]))
        i = j
    merged: list[tuple[int, str]] = []
    for at, t in out:
        if merged and t == "h" and merged[-1][1] in ("t", "d", "t\u0323", "d\u0323"):
            merged[-1] = (merged[-1][0], merged[-1][1] + "h")
        elif merged and t == "n\u0303" and merged[-1][1] == "j":
            merged[-1] = (merged[-1][0], "jn\u0303")
        else:
            merged.append((at, t))
    return merged


# ꦡ ꦣ (JGST th dh) are read as PUJL th dh: the texts write them for ꦛ ꦝ (dhateng with ꦣ 387
# times, with ꦝ 2,529), not as mahaprana.
LETTER = {**FOLD, "th": "th", "dh": "dh", "t\u0323h": "th", "d\u0323h": "dh", "jn\u0303": "ny"}


def fold(jgst: str) -> tuple[str, str, list[int], set[int]]:
    """The JGST in PUJL's letters, the JGST decomposed, where in it each PUJL letter came from,
    and where a doubled consonant was made one (the PUJL letter after it). Letters not in JGST
    (spaces, punctuation) become spaces."""
    toks = tokens(jgst)
    s = unicodedata.normalize("NFD", jgst.lower())
    out, src, undoubled = [], [], set()
    for n, (at, t) in enumerate(toks):
        p = LETTER.get(t)
        if p is None:
            out.append(" ")
            src.append(at)
            continue
        nxt = LETTER.get(toks[n + 1][1], "") if n + 1 < len(toks) else ""
        if t == "n\u0303" and nxt[:1] in ("c", "j"):
            p = "n"  # ña before ca ja: PUJL nc nj
        prev = LETTER.get(toks[n - 1][1], "") if n else ""
        if p and p == prev and p[0] not in VOWELS and nxt[:1] in VOWELS:
            undoubled.add(len(out))  # a doubled consonant before a vowel: one in PUJL
            continue
        for c in p:
            out.append(c)
            src.append(at)
    return "".join(out), s, src, undoubled


def parts(piece: str, segmenter):
    """The segmenter's spans, split further at dictionary hyphens within each word."""
    for start, end, word in segmenter.spans(piece):
        if "-" not in word:
            yield start, end, word
            continue
        # Only the hyphens need aligning. A silent ha or glide may be absent from the
        # reading, and a taling may have changed accent. Never search past this word.
        source = piece[start:end].replace("è", "é")
        cuts = [0]
        i = 0
        try:
            for part in word.replace("è", "é").split("-"):
                for c in part:
                    i = source.index(c, i) + 1
                cuts.append(i)
        except ValueError:
            yield start, end, word
            continue
        cuts[-1] = len(source)
        for a, b, part in zip(cuts, cuts[1:], word.split("-")):
            yield start + a, start + b, part


def words(jgst: str, segmenter) -> list[tuple[str, str]]:
    """(PUJL word, its JGST) for each word the segmenter finds in a JGST run."""
    pujl, s, src, undoubled = fold(jgst)
    src.append(len(s))  # end of the last span
    out = []
    for m in re.finditer(r"\S+", pujl):
        for start, end, word in parts(m.group(), segmenter):
            a, b = m.start() + start, m.start() + end
            j_from, j_to = src[a], src[b]
            spelled = unicodedata.normalize("NFC", s[j_from:j_to]).strip("/ ")
            before = s[:j_from].rstrip("/")[-1:]
            if a in undoubled or (spelled[:1] in "aiueo\u00e9\u011b\u00f6\u0101\u012b\u016b"
                                  and before.isalpha() and before not in "aiueo"):
                # The word's first vowel is no swara: a doubled consonant stood for its
                # ha (damělliŋ: damel ing), or the vowel is that of the consonant before
                # it (ꦏꦤꦶꦁ split as k | aning). Written as ha, which is no swara.
                spelled = "h" + spelled
            out.append((word, spelled))
    return out


_segmenter = None
_to_jgst = None


def held_out(text: str) -> bool:
    return hashlib.md5(text.encode()).hexdigest()[0] in "01"


def count(text: str) -> tuple[bool, collections.Counter]:
    return count_chunk((held_out(text), text))


def count_chunk(chunk: tuple[bool, str]) -> tuple[bool, collections.Counter]:
    global _segmenter, _to_jgst
    is_held, text = chunk
    if _segmenter is None:
        _segmenter = default_segmenter()
        _to_jgst = transform(AKSARA_TO_JGST)
    found: collections.Counter = collections.Counter()
    for run in RUN.findall(text):
        run = run.replace("\ua9cf", " ").replace("\u200c", "").replace("\u200d", "")
        if len(run) < 2:
            continue
        for pujl, jgst in words(_to_jgst.transliterate(run), _segmenter):
            found[pujl, jgst] += 1
    return is_held, found


def pages(path: Path):
    for _, el in ET.iterparse(bz2.open(path), events=("end",)):
        if el.tag.rsplit("}", 1)[-1] != "page":
            continue
        ns, text = el.find("./{*}ns"), el.find("./{*}revision/{*}text")
        if ns is not None and ns.text in NAMESPACES and text is not None and text.text:
            t = text.text
            if sum(len(r) for r in RUN.findall(t)) > 100:
                is_held = held_out(t)  # all chunks of a page belong in the same partition
                # Spread big pages across workers without cutting a run of aksara in two.
                start = 0
                while start < len(t):
                    end = min(start + 20000, len(t))
                    if tail := RUN.match(t, end):
                        end = tail.end()
                    yield is_held, t[start:end]
                    start = end
        el.clear()


def main() -> None:
    import icu  # Only needed for collation when writing the word list.

    ap = argparse.ArgumentParser()
    ap.add_argument("dumps", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--held", type=Path)
    args = ap.parse_args()
    total: collections.Counter = collections.Counter()
    held: collections.Counter = collections.Counter()
    with Pool() as pool:
        for dump in args.dumps:
            for is_held, found in pool.imap_unordered(count_chunk, pages(dump), chunksize=4):
                (held if is_held else total).update(found)
            print(f"{dump.name}: {sum(total.values())} words so far", file=sys.stderr)
    lexicon = default()
    if args.held:
        with args.held.open("w") as out:
            for (p, j), n in sorted(held.items()):
                out.write(f"{p}\t{j}\t{n}\n")
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    rows = [(p, j, n) for (p, j), n in total.items()
            if n >= 2 and lexicon.get(key(p)) and lexicon.get(key(p)).count >= 3]
    rows.sort(key=lambda r: (collator.getSortKey(r[0]), -r[2], r[1]))
    with args.out.open("w") as out:
        for p, j, n in rows:
            out.write(f"{p}\t{j}\t{n}\n")
    print(f"{len(rows)} rows, {len({r[0] for r in rows})} words", file=sys.stderr)


if __name__ == "__main__":
    main()
