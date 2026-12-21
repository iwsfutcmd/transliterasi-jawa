"""Word spaces for Javanese read out of aksara, from a dictionary.

The transforms of cldr-rbt put a space only where the aksara show that a word ends, so most words
run together: *ꦩꦔꦤ꧀ꦲꦠꦶ* comes out *manganhati*, *ꦲꦶꦏꦶꦲꦤ* *ikihana*. This splits such runs into
words, and drops the ha that the aksara write at the start of a word that begins with a vowel
(PUJL does not write it): *mangan ati*, *iki ana*.

A run is read as the cheapest sequence of words, a word costing -log of its frequency, and each
space a fixed amount more. A space is kept only where the cheapest reading without it costs
`margin` more, so a run that is one word, or that could be one, stays whole. A ha between vowels
where two words meet may go with either (*buku iki*, *bukuh iki*): a reading that puts the space
on its other side has the boundary too. A word is:

- a word in Robson & Wibisono, or one of four letters or more found at least `min_count` times in
  Wikimedia text, which costs more (mostly names; shorter ones are mostly abbreviations);
- a stem found at least `min_count` times in Wikimedia text, with a prefix and up to two suffixes,
  which PUJL writes joined to it (*udané*, *dipunarepaken*, *sirahku*), at a cost for each affix;
- a ha between two vowels may be silent, as Traditional spelling and Simplified inside a word
  write it (*ꦩꦲꦺꦴꦱ꧀* maos);
- anything else, at a high cost, so that one unknown word does not stop the rest of the run from
  being split (*nanging duwé fumarol kang*). A run that is all unknown is left whole.

Two words that repeat (*anak anak*), or repeat with an affix (*adep-adepan*, *kasendat-sendat*),
or that the lexicon writes with a hyphen and whose consonants repeat (*bola-bali*,
*pangarep-arep*), are joined with one. Letters are never changed, except that a silent ha is dropped and ˆ goes
where a space now falls (the word after it is capitalized, as jv-Latn-t-jv-java writes a swara
after a word). Taling takes é or è by the words found (`taling.py`), in a run left whole too.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import cache, lru_cache
from typing import Callable, TypeVar

from transliterasi_jawa import andhahan, taling
from transliterasi_jawa.lexicon import Lexicon, default, key

MARKS = "\u02c6'\u2018\u2019\u02bf-"
# A run of letters: what the transforms write inside a word.
RUN = re.compile("(?:[^\\W\\d_]|[\u0300-\u036f" + re.escape(MARKS) + "])+")
# Letter pairs that are one aksara in PUJL: a word never ends between them. The transforms put a
# space between two letters that would otherwise be read as one of these.
DIGRAPHS = {"dh", "th", "ng", "ny", "kh", "gh", "sy"}
# Words of two letters that stand alone; other two-letter pieces are not taken for words.
SHORT = {"ya", "yo", "lo", "bu", "ta", "to"}
# Affixes and clitics (as keys: no accents), which PUJL writes joined to their word.
PREFIXES = ("dipun", "kapi", "kami", "di", "ka", "ke", "sa", "pa", "pi", "dak", "tak", "kok")
SUFFIXES = ("nipun", "ipun", "kaken", "aken", "kake", "ake", "ana", "ane", "ne", "na", "ni", "an",
            "ku", "mu", "e", "a", "i")
# Suffixes on the second half of a word repeated (adep-adepan, omah-omahé, kanca-kancané).
REPEAT_SUFFIXES = {"e", "ne", "an", "ane", "ipun", "nipun", "ku", "mu", "ake", "aken"}
BOUND = {"ipun", "nipun", "aken", "kaken", "ake", "kake", "ane", "dipun"}


@dataclass(frozen=True)
class Settings:
    keep: int = 3              # a run that is a word this often or more is left whole
    min_count: int = 20        # a word must be at least this frequent, or in Robson & Wibisono
    split_cost: float = 1.0    # for each space
    wiki_only_cost: float = 4.0  # for a word not in Robson & Wibisono
    affix_cost: float = 5.0    # for each affix
    unknown_cost: float = 5.0    # for an unknown word
    unknown_letter: float = 3.0  # and for each of its letters
    min_unknown: int = 5       # letters in an unknown word
    fold_cost: float = 1.0     # for reading a consonant written twice as one
    margin: float = 9.0       # how much cheaper a reading with a space must be than one without
    max_word: int = 24


def letters(text: str) -> list[int]:
    """Where each letter (with its marks) starts in `text`."""
    return [i for i, c in enumerate(text) if not unicodedata.combining(c) and c not in MARKS]


def base(c: str) -> str:
    return unicodedata.normalize("NFD", c)[:1].lower()


def can_split(run: str, i: int) -> bool:
    end = i
    while end and run[end - 1] in MARKS:
        end -= 1
    before = run[max(0, end - 2):end]
    pair = base(before[-1:]) + base(run[i : i + 1])
    if pair == "gh" and base(before[-2:-1]) == "n":  # ng (cecak) and ha, not the rekan gh
        return True
    return pair not in DIGRAPHS


# A consonant written twice before a vowel, as Simplified aksara write a root's last consonant
# before a suffix (KAJ pp. 44-50: tulissan, omahhé, nglakonni).
TWICE = re.compile("(ng|ny|dh|th|[bcdfghjklmnpqrstvwxyz])\\1(?=[aeiouéè])", re.IGNORECASE)


# Letters the aksara must write and PUJL may not: a ha between vowels (ꦩꦲꦺꦴꦱ꧀ maos), the glide
# after i or e, u or o before another vowel (ꦢꦶꦪꦫꦤꦶ diarani, ꦏꦸꦮꦭꦶꦠꦱ꧀ kualitas; KAJ writes it,
# PUJL only in some words: piyé, kuwi), and the ha before a nasal and a consonant that starts a
# word (ꦲꦁꦒꦮꦺ nggawé, ꦲꦩ꧀ꦧꦺꦴꦠꦼꦤ꧀ mboten).
UNWRITTEN = re.compile("(?<=[aeiouéè])h(?=[aeiouéè])|(?<=[ieéè])y(?=[aeiouéè])"
                       "|(?<=[uo])w(?=[aeiouéè])|^a(?=(?:ng|ny|m|n(?![gy]))[bcdfgjklpqstvz])", re.IGNORECASE)


def readings(piece: str) -> list[str]:
    """The piece, and the piece without letters the aksara write and PUJL may not, at one or
    more of the places it has them (diyanggep → dianggep, kepulahuwan → kepulauan)."""
    places = list(UNWRITTEN.finditer(piece))[:4]
    out = [piece]
    for mask in range(1, 2 ** len(places)):
        reading, end = "", 0
        for i, m in enumerate(places):
            if mask >> i & 1:
                reading += piece[end : m.start()]
                end = m.end()
        out.append(reading + piece[end:])
    return out


def folded(piece: str) -> list[str]:
    """The piece with consonants written twice before a vowel written once, at one or more of
    the places it has them (tulissan → tulisan, gambarranné → gambarané)."""
    places = list(TWICE.finditer(piece))[:3]
    out = []
    for mask in range(1, 2 ** len(places)):
        reading, end = "", 0
        for i, m in enumerate(places):
            if mask >> i & 1:
                reading += piece[end : m.start()] + m.group(1)
                end = m.end()
        out.append(reading + piece[end:])
    return out


Reading = TypeVar("Reading", str, str | None)
Candidate = tuple[int, int, Reading, float, bool]


def groups_by_cost(words: list[Candidate[Reading]], n: int, settings: Settings,
                   loose: frozenset[int] = frozenset(),
                   forced: frozenset[int] = frozenset()) -> list[list[Candidate[Reading]]]:
    """Group the cheapest path at well-supported boundaries. Both segmenters supply candidates
    in increasing start order, so one pass each way gives the best cost to and from each cut."""
    inf = float("inf")
    split = settings.split_cost
    fwd, back = [inf] * (n + 1), [None] * (n + 1)
    fwd[0] = 0.0
    for w in words:
        a, b, _, cost, _ = w
        c = fwd[a] + (split if a else 0.0) + cost
        if c < fwd[b]:
            fwd[b], back[b] = c, w
    if fwd[n] == inf:
        return []
    path, b = [], n
    while b:
        path.append(back[b])
        b = back[b][0]
    path.reverse()
    if len(path) == 1:
        return [path]

    bwd = [inf] * (n + 1)
    bwd[n] = 0.0
    for a, b, _, cost, _ in reversed(words):
        bwd[a] = min(bwd[a], cost + (split if b < n else 0.0) + bwd[b])

    # Each candidate rules out just the cuts it crosses. Visit those cuts once per candidate
    # instead of scanning all candidates for each cut. A loose ha may go with either word
    # (buku iki, bukuh iki), so only a span crossing BOTH sides of it rules out the space.
    crossing = [inf] * (n + 1)
    for a, b, _, cost, _ in words:
        c = fwd[a] + (split if a else 0.0) + cost + (split if b < n else 0.0) + bwd[b]
        for i in range(a + 1 + (a in loose), b - (b - 1 in loose)):
            if c < crossing[i]:
                crossing[i] = c

    groups = [[path[0]]]
    for w in path[1:]:
        i = w[0]
        if crossing[i] - fwd[n] >= settings.margin or i in forced:
            groups.append([w])
        else:
            groups[-1].append(w)
    return groups


class Segmenter:
    def __init__(self, lexicon: Lexicon, settings: Settings = Settings(),
                 respell: Callable[[str], str] | None = None,
                 doubles: Callable[[str], str] | None = None):
        self.lexicon = lexicon
        self.s = settings
        self.respell = respell or (lambda word: word)  # é or è for each word's taling
        # the word as Simplified aksara write it at its suffixes (tulisan → tulissan); a piece
        # with a consonant written twice is read with it once only where this writes it so
        self.doubles = doubles
        # Most candidates are unknown substrings that occur only once in a book.
        self.word_cost = lru_cache(maxsize=1 << 16)(self._word_cost)

    def entry_cost(self, k: str) -> float | None:
        entry = self.lexicon.get(k)
        if not entry or (not entry.rw and (entry.count < self.s.min_count or len(k) < 4)):
            return None
        return self.lexicon.cost(entry) + (0.0 if entry.rw else self.s.wiki_only_cost)

    def _word_cost(self, k: str) -> float | None:
        """What a word costs, as itself or as a stem with affixes; None if it is not one."""
        best = None
        if (len(k) > 2 or k in SHORT) and k not in BOUND:
            best = self.entry_cost(k)
            for prefix in ("",) + PREFIXES:
                if not k.startswith(prefix):
                    continue
                for stem, n in self.strip_suffixes(k[len(prefix) :], 2):
                    affixes = n + (1 if prefix else 0)
                    if not affixes or len(stem) < 3:
                        continue
                    stem_entry = self.lexicon.get(stem)
                    if not stem_entry or stem_entry.count < self.s.min_count:
                        continue  # a stem takes affixes only if it is common in running text
                    cost = self.entry_cost(stem)
                    if cost is not None:
                        cost += affixes * self.s.affix_cost
                        if best is None or cost < best:
                            best = cost
        return best

    def strip_suffixes(self, k: str, depth: int) -> list[tuple[str, int]]:
        out = [(k, 0)]
        if depth:
            for suffix in SUFFIXES:
                if k.endswith(suffix) and len(k) > len(suffix):
                    out += [(stem, n + 1) for stem, n in self.strip_suffixes(k[: -len(suffix)], depth - 1)]
        return out

    def known(self, piece: str) -> tuple[str, float] | None:
        """The piece's best reading as a word, and its cost; None if it is not one. A piece with
        a consonant written twice may be read with it once where Simplified aksara would write
        the word so (KAJ pp. 44-50: *tulissan* is *tulisan*), at a small cost, so that a word
        written so in the lexicon too keeps it only if it is common so (*dhèwèké*, not
        *dhewekke*). Two words that meet at one consonant (*kang ngetokake*) and words that keep
        it twice (*massa*, *Mekkah*) are not folded."""
        best = None
        for n, reading in enumerate(readings(piece)):
            # without a ha, only as a word the lexicon has whole (maos), not as stem and affixes
            k = key(reading)
            cost = self.word_cost(k) if n == 0 else (None if k in BOUND else self.entry_cost(k))
            if cost is not None and (best is None or cost < best[1]):
                best = (reading, cost)
        for reading in folded(piece) if self.doubles else ():
            if key(self.doubles(reading)) != key(piece):
                continue  # not a root and suffix (kangngetokake, massa, Mekkah)
            k = key(reading)
            cost = None if k in BOUND else self.word_cost(k)
            if cost is not None and (best is None or cost + self.s.fold_cost < best[1]):
                best = (reading, cost + self.s.fold_cost)
        return best

    def candidates(self, run: str, starts: list[int]) -> list[Candidate[str]]:
        """Every word the run could hold, as letters a to b: (a, b, reading, cost, known)."""
        s, n = self.s, len(starts) - 1
        out = []
        for a in range(n):
            if a and not can_split(run, starts[a]):
                continue
            i = starts[a]
            silent_h = a > 0 and run[i] in "hH" and a + 1 < n and base(run[starts[a + 1]]) in "aeiou"
            for b in range(a + 1, min(n, a + s.max_word) + 1):
                if b < n and not can_split(run, starts[b]):
                    continue
                best = None
                for drop in (False, True) if silent_h else (False,):
                    found = self.known(run[starts[a + 1] if drop else i : starts[b]])
                    if found and (best is None or found[1] < best[1]):
                        best = (found[0], found[1], True)
                if b - a >= s.min_unknown or (a == 0 and b == n):
                    unknown = s.unknown_cost + s.unknown_letter * (b - a)
                    if best is None or unknown < best[1]:
                        best = (run[i : starts[b]], unknown, False)
                if best:
                    out.append((a, b) + best)
        return out

    def run(self, run: str) -> str:
        """The run with spaces at well-supported word boundaries."""
        return " ".join(word for _, _, word in self.spans(run))

    def spans(self, run: str) -> list[tuple[int, int, str]]:
        """(Start, end, reading) for each word, with offsets in the original run. A reading
        may lose letters, gain hyphens or take different accents."""
        s = self.s
        whole = self.lexicon.get(key(run))
        if whole and whole.count >= s.keep:
            found = self.known(run)  # or as it is more often written (biyasane: biasane)
            return [(0, len(run), self.hyphenate(self.respell(found[0] if found else run)))]
        starts = letters(run) + [len(run)]
        n = len(starts) - 1
        if n < 3:
            return [(0, len(run), self.respell(run))]
        words = self.candidates(run, starts)
        loose = frozenset(i for i in range(1, n) if self.loose_h(run, starts, i))
        groups = groups_by_cost(words, n, s, loose=loose)
        if not groups:
            return [(0, len(run), self.respell(run))]
        spans = {(a, b): reading for a, b, reading, _, known in words if known}
        out = []
        for group in groups:
            if len(group) == 1:
                word = self.respell(group[0][2])
                word = self.hyphenate(word) if group[0][4] else word
            elif whole := spans.get((group[0][0], group[-1][1])):  # or one word (taun-taun)
                word = self.hyphenate(self.respell(whole))
            else:  # words too close to call stay together, each with its own é and è, and
                # with its letters as written: a consonant folded depends on where words meet
                word = "".join(self.respell(run[starts[a] : starts[b]]) for a, b, *_ in group)
            if out and word.startswith("\u02c6"):  # ˆ marked a swara after a consonant
                word = word[1:2].upper() + word[2:]
            start, end = starts[group[0][0]], starts[group[-1][1]]
            if not out:
                word = run[:start] + word  # preserve a leading quote or hyphen
                if len(groups) > 1:
                    word = word.rstrip("\u02c6")
                start = 0
            out.append((start, end, word))
        return out

    @staticmethod
    def loose_h(run: str, starts: list[int], i: int) -> bool:
        """Whether letter i is a ha between vowels, which may end one word or start the next."""
        return (0 < i < len(starts) - 2 and run[starts[i]] in "hH"
                and base(run[starts[i - 1]]) in "aeiou" and base(run[starts[i + 1]]) in "aeiou")

    def hyphenate(self, word: str) -> str:
        """The word with the hyphens the lexicon writes in it (buku-buku)."""
        where = self.lexicon.hyphens(key(word))
        if not where or "-" in word:
            return word
        at = letters(word)
        cuts = [at[j] for j in where if j < len(at)]
        for i in reversed(cuts):
            word = word[:i] + "-" + word[i:]
        return word

    def reduplicated(self, first: str, second: str) -> bool:
        """Whether two words are one reduplicated word: the same (with or without a silent ha), or
        a pair the lexicon hyphenates whose consonants repeat (bola-bali, pangarep-arep)."""
        if not first or not second:
            return False
        if first.replace("h", "") == second.replace("h", ""):
            return True
        if self.affixed_repeat(first, second):
            return True
        c1, c2 = re.sub("[aeiou]", "", first), re.sub("[aeiou]", "", second)
        return self.lexicon.hyphenated(first, second) and (c1 == c2 or c1.endswith(c2))

    def affixed_repeat(self, first: str, second: str) -> bool:
        """Whether the second word repeats the first with a suffix (adep-adepan, omah-omahé), or the
        first repeats the second with a prefix (kasendat-sendat): a stem of three letters or more,
        or four with a prefix."""
        for prefix in ("",) + PREFIXES:
            if not first.startswith(prefix):
                continue
            stem = first[len(prefix) :]
            if len(stem) < 3:
                continue
            if second == stem and prefix and len(stem) >= 4:
                return True
            if second.startswith(stem) and second[len(stem) :] in REPEAT_SUFFIXES:
                return True
        return False

    def redouble(self, text: str) -> str:
        """Joins with a hyphen two words that repeat, or that the lexicon hyphenates."""
        out, last = [], 0
        matches = list(RUN.finditer(text))
        for m, n in zip(matches, matches[1:]):
            out.append(text[last : m.end()])
            gap = text[m.end() : n.start()]
            if gap == " " and self.reduplicated(key(m.group()), key(n.group())):
                gap = "-"
            out.append(gap)
            last = n.start()
        out.append(text[last:])
        return "".join(out)

    def __call__(self, text: str) -> str:
        return self.redouble(RUN.sub(lambda m: self.run(m.group()), text))


@cache
def default_segmenter(traditional: bool = False) -> Segmenter:
    """The segmenter for text read from Simplified aksara, or from Traditional, which writes no
    consonant twice at a suffix (KAJ p. 124), so that one folds none."""
    return Segmenter(default(), respell=taling.respell,
                     doubles=None if traditional else andhahan.respell)


def segment(text: str, segmenter: Segmenter | None = None, traditional: bool = False) -> str:
    """`text`, with spaces between the words of each run of letters; `traditional` if it was
    read from Traditional aksara."""
    return (segmenter or default_segmenter(traditional))(text)
