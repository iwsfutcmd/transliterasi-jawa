"""Word spaces found in the aksara, before they are read as Latin.

Aksara Jawa run on without spaces. The segmenter finds the words in the aksara themselves, with
word lists in aksara: each word of the lexicon in its standard spelling (`taling.spelled`),
written by jv-Java-t-jv-latn in Simplified spelling (as it is, with KAJ's doubling at its
suffixes, `andhahan.respell`, and without accents, as text without them is written: *nggawe*
ꦲꦁꦒꦮꦼ), and in Traditional spelling, and a name that starts with a vowel also with the aksara
swara it takes after another word (ꦆꦤ꧀ꦢꦺꦴꦤꦺꦱꦶꦪ). Aksara written the same are one entry, counted
together (*maos*, *mahos*: ꦩꦲꦺꦴꦱ꧀), spelled as the commonest.

Between words it puts U+200B, which the cldr-rbt readers read as a word space, so that the
aksara are read with their word starts (ha read as a vowel, swara after a word as a capital) and
ends (taling è), and each word it knows is then given its lexicon spelling: é and è, and no
glide or ha that PUJL does not write (*ꦢꦶꦪꦫꦤꦶ* diarani).

The search is the Latin segmenter's (`segment.py`): the cheapest reading by word frequency, with
a space only where the cheapest reading without it costs `margin` more, over aksara units (a
letter and the marks after it: a word starts only at a letter). A piece the lists lack may still
be a known stem with affixes, or a known word without a glide or ha, as the Latin segmenter
reads the reader's letters (`Segmenter.known`).

The word lists take some seconds to make, and are kept in the user's cache directory
(``$XDG_CACHE_HOME/transliterasi-jawa``, or ``~/.cache``), named by a checksum of the files they
are made from.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import unicodedata
from functools import cache, lru_cache
from pathlib import Path

from transliterasi_jawa import andhahan, hiatus, taling
from transliterasi_jawa.lexicon import DATA, default, key
from transliterasi_jawa.segment import BOUND, RUN, SHORT, Segmenter, Settings, default_segmenter, letters
from transliterasi_jawa.transforms import ROOT, to_aksara, to_latin

# A run of aksara letters and marks, and pangrangkep, which ends a word but no run. ZWNJ is not in
# one: after pangkon it is a comma (ꦧꦥꦏ꧀\u200cꦲꦶꦧꦸ bapak, ibu).
AKSARA = re.compile("[\ua980-\ua9c0\ua9cf]+")
PUJL_WORD = re.compile("[a-zéè]+")
ANA = "ꦲꦤ"  # ꦲꦤ ana, written before a name to see its swara
MAX_UNITS = 16
SETTINGS = Settings(margin=8.0)  # tuned on the even half of the Wikipedia sentences
VERSION = "2"  # of the word lists' making: change it with `forms`
# Aksara swara: inside a word (a loan's, KAJ p. 73: ꦩꦄꦥ꦳꧀ maaf) the readers need U+2060 before it,
# or they read it as a word start, as after a word it is (ꦔꦗꦏ꧀ꦄꦧ꧀ꦢꦸꦭ꧀ ngajak Abdul).
INNER_MARK = re.compile("\u02c6(.)", re.S)
INNER_SWARA = re.compile("(?<=[\ua980-\ua9c0])(?=[\ua984-\ua988\ua98c-\ua98e])")
# a swara after pangkon, cecak, layar or wignyan, which end a syllable: a word starts with it
WORD_START = re.compile("[\ua980-\ua983\ua9c0][\ua984-\ua988\ua98c-\ua98e]")
# a swara after a vowel: not after pangkon, cecak, layar or wignyan, which end a syllable
VOWEL_SWARA = re.compile("(?<=[\ua984-\ua9bf])(?=[\ua984-\ua988\ua98c-\ua98e])")
# -aké and -aken after a vowel are -kaké and -kaken; most of KAJ's examples write their k with
# pangkon and ha (pp. 70-71: ꦲꦤ꧀ꦢꦢꦺꦏ꧀ꦲꦏꦺ ndadékaké), which the readers take for a word that ends in
# k and one that starts with a vowel. Where no mark closes its last syllable (aké and aken are no
# words of their own; ꦲꦤꦏ꧀ꦲꦏꦺꦃ is anak akèh) it is read as ka, ꦏ꧀ꦲꦏꦺ as ꦏꦏꦺ, and no word
# starts at its ha.
KAKE = re.compile("\ua98f\ua9c0\ua9b2(?=\ua98f[\ua9ba\ua9bc](?:\ua9a4\ua9c0)?"
                  "(?![\ua980-\ua983\ua9b3-\ua9c0]))")  # with taling or pepet: -kaké, -kake

Entry = tuple[int, bool, str]  # count, in Robson & Wibisono, spelling


def forms(spelled: str, k: str) -> list[tuple[str, str]]:
    """The aksara of a word spelled `spelled` (its key `k`): ("S" or "T", aksara)."""
    out = [("S", to_aksara(spelled)), ("T", to_aksara(spelled, True))]
    doubled = andhahan.respell(spelled)
    if doubled != spelled:
        out.append(("S", to_aksara(doubled)))
    # with the swara or dirga mure a loan or name takes for a vowel after a (hiatus.py)
    if hiatus.edits(spelled):
        out += [("S", to_aksara(hiatus.respell(spelled, simplified=True))),
                ("T", to_aksara(hiatus.respell(spelled), True))]
    if k != spelled and PUJL_WORD.fullmatch(k):
        out += [("S", to_aksara(k)), ("T", to_aksara(k, True))]
    if spelled[0] in "aiueoéè":
        name = spelled[0].upper() + spelled[1:]
        for system, traditional in (("S", False), ("T", True)):
            written = to_aksara("ana " + name, traditional)
            if written.startswith(ANA):
                out.append((system, written[len(ANA) :]))
    return out


def sources() -> list[Path]:
    """The files the word lists are made from."""
    return ([DATA / name for name in ("lexicon.tsv", "wikimedia.tsv", "leipzig.tsv", "rw.txt", "aksara.tsv",
                                      "hiatus.tsv")]
            + sorted((ROOT / "common" / "transforms").glob("jv-*.xml"))
            + [Path(__file__).with_name(name) for name in ("taling.py", "andhahan.py", "hiatus.py", "normalize.py")])


def checksum() -> str:
    h = hashlib.sha256(VERSION.encode())
    for path in sources():
        if path.exists():
            h.update(path.name.encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:16]


def make(keep: int) -> dict[str, dict[str, Entry]]:
    """The word lists, of the lexicon's words that a reading can use: Robson & Wibisono's, and
    any written `keep` times or more."""
    lists: dict[str, dict[str, list]] = {"S": {}, "T": {}}
    for k, entry in default().entries.items():
        if not (entry.rw or entry.count >= keep):
            continue
        spelled = (taling.spelled(k) or k).replace("-", "").replace("'", "")
        if not PUJL_WORD.fullmatch(spelled):
            continue
        for system, aksara in set(forms(spelled, k)):
            e = lists[system].setdefault(aksara, [0, False, spelled, 0])
            e[0] += entry.count
            e[1] = e[1] or entry.rw
            if entry.count > e[3]:
                e[2], e[3] = spelled, entry.count
    return {system: {a: (e[0], e[1], e[2]) for a, e in d.items()} for system, d in lists.items()}


@cache
def word_lists() -> dict[str, dict[str, Entry]]:
    """{"S": {aksara: (count, rw, spelling)}, "T": …}, from the cache if it is there."""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "transliterasi-jawa"
    path = base / f"aksara-words-{checksum()}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {system: {a: (e[0], e[1], e[2]) for a, e in d.items()} for system, d in data.items()}
    except (OSError, ValueError):
        pass
    lists = make(SETTINGS.keep)
    try:
        base.mkdir(parents=True, exist_ok=True)
        for old in base.glob("aksara-words-*.json"):
            old.unlink()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(lists, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass  # a read-only cache: made again next time
    return lists


def joined(word: str, found: bool = True) -> str:
    """The aksara with U+2060 before a swara inside a word, so the readers keep it in: in a word
    found, each one (baˆit); in a run no word was found in, one after a vowel (maˆérah), where a
    space would as likely be false; after pangkon, cecak, layar or wignyan one starts a word."""
    return (INNER_SWARA if found else VOWEL_SWARA).sub("\u2060", word)


def inside(word: str) -> str:
    """Pieces read on their own, joined as one word: its swara with no mark and no capital
    (malaˆé + kating: malaékating); the reading gives the word its capital."""
    return INNER_MARK.sub(lambda m: m[1].lower(), word)


def units(run: str) -> list[int]:
    """Where each aksara unit (a letter, or a mark with nothing before it) starts in `run`."""
    return [i for i, c in enumerate(run) if i == 0 or unicodedata.category(c) not in ("Mn", "Mc", "Cf")]


class AksaraSegmenter:
    def __init__(self, traditional: bool = False, settings: Settings = SETTINGS,
                 latin: Segmenter | None = None):
        self.traditional = traditional
        self.s = settings
        self.words = word_lists()["T" if traditional else "S"]
        self.lexicon = default()
        self.latin = latin or default_segmenter(traditional)
        self.read = lru_cache(maxsize=1 << 16)(self._read)
        self.cost = lru_cache(maxsize=1 << 16)(self._cost)

    def _read(self, aksara: str) -> str:
        return to_latin(KAKE.sub("\ua98f", aksara), self.traditional)

    def _cost(self, span: str) -> tuple[str, float] | None:
        """The span's spelling and cost as a word: from the word lists, or as the Latin segmenter
        reads the reader's letters (a stem with affixes, a word without a glide); None if it is
        not one."""
        s, e = self.s, self.words.get(span)
        if e:
            count, rw, spelled = e
            k = key(spelled)
            if (len(k) > 2 or k in SHORT) and k not in BOUND and (rw or (count >= s.min_count and len(k) >= 4)):
                return spelled, self.lexicon.cost_of(count) + (0.0 if rw else s.wiki_only_cost)
        reading = self.read(span)
        if " " in reading or "\u02c6" in reading:
            return None
        return self.latin.known(reading)

    def split(self, run: str) -> list[tuple[str, str | None]]:
        """The run's words: (aksara, spelling, if it is a word known as a whole)."""
        s = self.s
        whole = self.words.get(run)
        if whole and whole[0] >= s.keep:
            return [(run, whole[2])]
        starts = units(run) + [len(run)]
        n = len(starts) - 1
        if n < 2:
            return [(run, None)]
        words = []
        for a in range(n):
            if a and starts[a] >= 2 and KAKE.match(run, starts[a] - 2):
                continue  # the ha of -kaké: ꦢꦶꦒꦸꦤꦏ꧀ꦲꦏꦺ, not ꦢꦶꦒꦸꦤꦏ꧀ ꦲꦏꦺ
            for b in range(a + 1, min(n, a + MAX_UNITS) + 1):
                span = run[starts[a] : starts[b]]
                size = len(letters(self.read(span)))
                if size > s.max_word:
                    break
                found = self.cost(span)
                best = (found[0], found[1], True) if found else None
                if size >= s.min_unknown or (a == 0 and b == n):
                    unknown = s.unknown_cost + s.unknown_letter * size
                    if best is None or unknown < best[1]:
                        best = (None, unknown, False)
                if best:
                    words.append((a, b) + best)
        inf = float("inf")
        split = s.split_cost
        fwd, back = [inf] * (n + 1), [None] * (n + 1)
        fwd[0] = 0.0
        for w in sorted(words, key=lambda w: w[1]):
            a, b, _, cost, _ = w
            c = fwd[a] + (split if a else 0.0) + cost
            if c < fwd[b]:
                fwd[b], back[b] = c, w
        bwd = [inf] * (n + 1)
        bwd[n] = 0.0
        for w in sorted(words, key=lambda w: -w[0]):
            a, b, _, cost, _ = w
            bwd[a] = min(bwd[a], cost + (split if b < n else 0.0) + bwd[b])
        if fwd[n] == inf:
            return [(run, None)]
        path, b = [], n
        while b > 0:
            path.append(back[b])
            b = back[b][0]
        path.reverse()
        # the cheapest reading with no space at each boundary
        through = [(fwd[a] + (split if a else 0.0) + cost + (split if b < n else 0.0) + bwd[b], a, b)
                   for a, b, _, cost, _ in words]
        groups = [[path[0]]]
        for w in path[1:]:
            unsplit = min((c for c, a, b in through if a < w[0] < b), default=inf)
            if unsplit - fwd[n] >= s.margin or WORD_START.match(run, starts[w[0]] - 1):
                groups.append([w])
            else:
                groups[-1].append(w)
        out = []
        for group in groups:
            span = run[starts[group[0][0]] : starts[group[-1][1]]]
            if len(group) == 1:
                out.append((span, group[0][2]))
            elif found := self.cost(span):
                out.append((span, found[0]))
            else:  # words too close to call: together, each with its own letters
                pieces = [w[2] or taling.respell(self.read(run[starts[w[0]] : starts[w[1]]])) for w in group]
                out.append((span, inside("".join(pieces))))
        return out

    def breaks(self, aksara: str) -> str:
        """The aksara with U+200B between the words found."""
        return AKSARA.sub(lambda m: "\u200b".join(joined(a, bool(w)) for a, w in self.split(m.group())),
                          aksara)

    def __call__(self, aksara: str) -> str:
        """The aksara read as Latin, with word spaces: U+200B between the words found, read by
        the transform, and each word known given its lexicon spelling."""
        aksara = unicodedata.normalize("NFC", aksara)
        words, pieces, last = [], [], 0
        for m in AKSARA.finditer(aksara):
            pieces.append(aksara[last : m.start()])
            found = self.split(m.group())
            words += found
            pieces.append("\u200b".join(joined(a, bool(w)) for a, w in found))
            last = m.end()
        pieces.append(aksara[last:])
        read = self.read("".join(pieces))
        return self.latin.redouble(self.spell(read, words) or self.respell(read))

    def respell(self, read: str) -> str:
        return RUN.sub(lambda m: self.latin.hyphenate(taling.respell(m.group())), read)

    def spell(self, read: str, words: list[tuple[str, str | None]]) -> str | None:
        """The reading with each known word in its lexicon spelling, and taling.respell on the
        others; None where the reading's words cannot be lined up with the aksara's."""
        tokens = list(RUN.finditer(read))
        out, last, t = [], 0, 0
        for aksara, spelled in words:
            want = "".join(key(w) for w in RUN.findall(self.read(aksara)))
            if not want:
                continue
            got, first = "", t
            while t < len(tokens) and len(got) < len(want):
                got += key(tokens[t].group())
                t += 1
            if got != want:
                return None
            start, end = tokens[first].start(), tokens[t - 1].end()
            out.append(read[last:start])
            written = read[start:end]
            if spelled:
                word = self.latin.hyphenate(spelled)
                if written[0] == "\u02c6":  # swara where no capital can say it: kept
                    word = "\u02c6" + word
                elif written[0].isupper():
                    word = word[0].upper() + word[1:]
                out.append(word)
            else:
                out.append(self.respell(written))
            last = end
        if t != len(tokens):
            return None
        out.append(read[last:])
        return "".join(out)


@cache
def default_aksara_segmenter(traditional: bool = False) -> AksaraSegmenter:
    return AksaraSegmenter(traditional)


def segment_aksara(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, with the word spaces found in the aksara."""
    return default_aksara_segmenter(traditional)(aksara)


def breaks(aksara: str, traditional: bool = False) -> str:
    """The aksara with U+200B between the words found in them."""
    return default_aksara_segmenter(traditional).breaks(aksara)
