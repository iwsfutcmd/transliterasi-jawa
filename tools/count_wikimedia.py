"""Word counts from Javanese Wikimedia dumps (Wikipedia, Wikisource, Wiktionary).

    python tools/count_wikimedia.py --out katantra/words/jv/wikimedia.tsv --held ~/jv-held.txt \\
        jvwiki-latest-pages-articles.xml.bz2 jvwikisource-… jvwiktionary-…

Dumps: https://dumps.wikimedia.org/<project>/latest/<project>-latest-pages-articles.xml.bz2.
Articles only (namespace 0, no redirects), markup stripped with mwparserfromhell. Words are runs
of letters, with an apostrophe or hyphen inside, in Latin script; they are counted lowercased and
in NFC. One article in 16 (by the MD5 of its text) is held out: not counted, but written to
`--held` for `tools/sample_heldout.py`, so the segmenter can be measured on text it has not seen.

An article is counted only if its spelling is standard (`tools/orthography.py`): without final -o
(*opo* for *apa*) and without the pre-1972 spelling (*djawa*, *tahoen*). In the articles that
are, a line with more Indonesian or English function words than Javanese ones (a quotation, a
list of references) is left out. How many articles were left out, and why, goes to stderr.

The counts come from text under CC BY-SA 4.0, and `katantra/words/jv/wikimedia.tsv` is shared under it too.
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
from collections.abc import Iterator
from multiprocessing import Pool
from pathlib import Path

import mwparserfromhell
import icu

sys.path.insert(0, str(Path(__file__).resolve().parent))
from orthography import Profile  # noqa: E402

WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[\u0300-\u036f]|['\u2019\u02bc-](?=[^\W\d_]))*")
LATIN = icu.UnicodeSet(r"[[:Latin:][:M:]['\u2019\u02bc\-]]")
MIN_COUNT = 2


def articles(path: Path) -> Iterator[str]:
    for _, el in ET.iterparse(bz2.open(path), events=("end",)):
        if el.tag.rsplit("}", 1)[-1] != "page":
            continue
        ns, text = el.find("./{*}ns"), el.find("./{*}revision/{*}text")
        if ns is not None and ns.text == "0" and text is not None and text.text:
            if not re.match(r"#(redirect|alih)", text.text, re.I):
                yield text.text
        el.clear()


def held_out(wikitext: str) -> bool:
    return hashlib.md5(wikitext.encode()).hexdigest()[0] == "0"


def plain(wikitext: str) -> str:
    try:
        return unicodedata.normalize("NFC", mwparserfromhell.parse(wikitext).strip_code())
    except Exception:  # mwparserfromhell gives up on a few pages; skip them
        return ""


def count(wikitext: str) -> tuple[collections.Counter[str] | None, str, str | None]:
    """Word counts (None for a held-out article), held-out text, and why the article was left
    out, if it was."""
    text = plain(wikitext)
    if held_out(wikitext):
        return None, text, None
    words: collections.Counter[str] = collections.Counter()
    verdict = Profile.of(text).spelling()
    if verdict:
        return words, "", verdict
    for line in text.splitlines():
        if Profile.of(line).language():
            continue
        for match in WORD.finditer(line):
            word = match.group().replace("\u2019", "'").replace("\u02bc", "'").lower()
            if LATIN.containsAll(word):
                words[word] += 1
    return words, "", None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dumps", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--held", type=Path, required=True)
    args = ap.parse_args()
    total: collections.Counter[str] = collections.Counter()
    with Pool() as pool, args.held.open("w") as held:
        for dump in args.dumps:
            why: collections.Counter[str] = collections.Counter()
            for words, text, verdict in pool.imap_unordered(count, articles(dump), chunksize=50):
                if words is None:
                    held.write(text + "\n\x00\n")
                    why["held out"] += 1
                else:
                    total.update(words)
                    why[verdict or "counted"] += 1
            print(f"{dump.name}: {dict(why.most_common())}", file=sys.stderr)
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    rows = sorted((w for w, n in total.items() if n >= MIN_COUNT), key=collator.getSortKey)
    with args.out.open("w") as out:
        for word in rows:
            out.write(f"{word}\t{total[word]}\n")


if __name__ == "__main__":
    main()
