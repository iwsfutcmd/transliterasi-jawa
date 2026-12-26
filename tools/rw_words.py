"""Javanese word forms from Robson & Wibisono's dictionary, as a bare word list.

    python tools/rw_words.py <Javanese English Dictionary.epub> > katantra/words/jv/rw.txt

Stuart Robson and Singgih Wibisono, *Javanese English Dictionary* (Periplus, 2002). The EPUB marks
Javanese in bold: headwords, derived forms and set phrases. This keeps the words of bold runs of
up to four words and writes each word once, sorted, with no gloss, label, phrase or example: the
list says which words the dictionary has, and nothing else from it. Longer bold runs (proverbs,
sentences, and glosses set in bold by mistake) are skipped whole.

English glosses set in bold by mistake still slip through as single words (*cook*, *with*);
`tools/build_lexicon.py` drops those it can tell from Javanese.
"""

from __future__ import annotations

import html
import re
import sys
import unicodedata
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import icu

BOLD = {"textStyle2", "textStyle6", "textStyle9", "textStyle11", "textStyle15", "textStyle23",
        "sgc-1", "sgc-3"}
MAX_WORDS = 4
NUMBERING = re.compile(r"\b(?:I|II|III|IV|V|VI|VII|VIII|IX|X)\b|\d+|½")
SEPARATORS = re.compile(r"[;,:.!?()\[\]/]| or ")
STRIP = "-'\u2019\u2018\u00ad\"\u201c\u201d*"


class Entries(HTMLParser):
    """The bold runs of each paragraph."""

    def __init__(self) -> None:
        super().__init__()
        self.paragraphs: list[list[str]] = []
        self.runs: list[str] | None = None
        self.stack: list[tuple[str, bool]] = []
        self.last_bold = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "p":
            self.runs, self.stack, self.last_bold = [], [], False
            return
        classes = set((dict(attrs).get("class") or "").split())
        self.stack.append((tag, bool(classes & BOLD) or tag in ("b", "strong")))

    def handle_endtag(self, tag: str) -> None:
        if tag == "p":
            if self.runs is not None:
                self.paragraphs.append(self.runs)
            self.runs = None
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self.runs is None:
            return
        bold = any(b for _, b in self.stack)
        if bold and self.last_bold:
            self.runs[-1] += data
        elif bold:
            self.runs.append(data)
        self.last_bold = bold if data.strip() or not bold else self.last_bold


def words(run: str) -> list[str]:
    out = []
    for part in SEPARATORS.split(NUMBERING.sub("", run)):
        for word in part.split():
            word = word.replace("\u00ad", "").strip(STRIP)
            if word and word != "-":
                out.append(word)
    return out


def main(epub: Path) -> None:
    found: set[str] = set()
    with zipfile.ZipFile(epub) as book:
        for name in sorted(book.namelist()):
            if not re.fullmatch(r"OEBPS/Text/DICTIONARY-.*\.xhtml", name):
                continue
            parser = Entries()
            parser.feed(book.read(name).decode("utf-8"))
            for runs in parser.paragraphs:
                for run in runs:
                    ws = words(unicodedata.normalize("NFC", html.unescape(run)))
                    if len(ws) <= MAX_WORDS:
                        found.update(ws)
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    for word in sorted(found, key=collator.getSortKey):
        print(word)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
