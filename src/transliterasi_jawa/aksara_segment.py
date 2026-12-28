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

Use a matching precompiled dictionary when available. Otherwise generate the word lists
and keep them in the user's cache directory
(``$XDG_CACHE_HOME/transliterasi-jawa``, or ``~/.cache``), named by a checksum of the files they
are made from.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from collections.abc import Mapping
from functools import cache, lru_cache
from pathlib import Path

from transliterasi_jawa import andhahan, hiatus, taling
from transliterasi_jawa._analysis import Span
from transliterasi_jawa.lexicon import DATA, WORDS, Lexicon, compiled, default, key
from transliterasi_jawa.segment import (
    BOUND, RUN, SHORT, Segmenter, Settings, default_segmenter, groups_by_cost, letters,
)
from transliterasi_jawa.transforms import ICU4X, SIMPLIFIED, TRADITIONAL, TRANSFORMS, to_aksara, to_latin

# A run of aksara letters and marks, and pangrangkep, which ends a word but no run. ZWNJ is not in
# one: after pangkon it is a comma (ꦧꦥꦏ꧀\u200cꦲꦶꦧꦸ bapak, ibu).
AKSARA = re.compile("[\ua980-\ua9c0\ua9cf]+")
# These would be counted as part of the transform's Latin words by RUN. Keep them
# outside spelling recovery and reduplication, even when touching an aksara word.
PASSTHROUGH = re.compile(r"[^\W\d_\ua980-\ua9df]+|[\u0300-\u036f'‘’-]+")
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

# A doubled consonant after layar, including a rekan with cecak telu.
AFTER_LAYAR = re.compile(r"ꦂ([ꦏ-ꦲ]꦳?)꧀\1")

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
    return ([DATA / name for name in ("lexicon.tsv", "jgst_defaults.tsv")]
            + [WORDS / name for name in ("wikimedia.tsv", "leipzig.tsv", "rw.txt", "aksara.tsv", "hiatus.tsv")]
            + sorted(TRANSFORMS.glob("jv-*.xml"))
            + [Path(__file__).with_name(name) for name in ("taling.py", "andhahan.py", "hiatus.py",
                                                            "normalize.py", "lexicon.py", "annotate.py", "transforms.py")])


def source_hashes() -> dict[str, str]:
    """Count CRLF and LF checkouts of the same sources as identical."""
    return {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sources() if p.exists()}


def checksum() -> str:
    inputs = [VERSION, SETTINGS.keep, source_hashes()]
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def make(keep: int) -> dict[str, dict[str, Entry]]:
    """The word lists, of the lexicon's words that a reading can use: Robson & Wibisono's, and
    any written `keep` times or more."""
    lists: dict[str, dict[str, list]] = {"S": {}, "T": {}}
    # Source order decides ties between equally frequent spellings.
    lexicon = default() if compiled() is None else Lexicon.read(DATA / "lexicon.tsv")
    for k, entry in lexicon.entries.items():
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


def database():
    """Use the source tables when building or when release data does not match."""
    path = DATA / "aksara.sqlite3"
    if not ICU4X or not path.is_file() or os.environ.get("TRANSLITERASI_JAWA_PRECOMPILED") == "0":
        return None
    try:
        from transliterasi_jawa._dictionary import load
    except ImportError:  # Python built without SQLite
        return None
    return load(path, checksum())


@cache
def word_lists() -> dict[str, Mapping[str, Entry]]:
    """{"S": {aksara: (count, rw, spelling)}, "T": …}, from the cache if it is there."""
    db = compiled()
    if db is not None:
        return db.words
    fingerprint = checksum()
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "transliterasi-jawa"
    if ICU4X:
        base /= "icu4x"
    path = base / f"aksara-words-{fingerprint[:16]}.json"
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


# The bundled PUJL readers give independent readings on either side of
# two open syllables here. The left one ends in a vowel, with no pangkon
# or layar before it whose lookahead could change at the end of a span.
# Starting the right one afresh must not trigger the initial ha or medial
# nga rules. Require an ordinary vowel or a bare consonant on that side
# too, keeping pangkon, taling and doubled consonant contexts together.
_REUSE = re.compile(r"(?<![꧀ꦂ])[ꦏ-ꦱ][ꦶꦸꦼ]?(?=[ꦏ-ꦓꦕ-ꦱ](?:[ꦏ-ꦲꦶꦸꦼ]|$))")
_READER_HASHES = {
    SIMPLIFIED: "9dca449a8d06fe17d582c9a03b6621bc2ce6c6cb5df49466dae58d78f41c1c50",
    TRADITIONAL: "7fe2acb803ff57b846454d62b62b95e74d8cebce0fcbb244084bda49c74371e6",
}


def _can_reuse(traditional: bool) -> bool:
    """Use whole transforms until a new rule revision has been checked."""
    if not ICU4X:
        return False
    name = TRADITIONAL if traditional else SIMPLIFIED
    rules = (TRANSFORMS / f"{name}.xml").read_text(encoding="utf-8")
    return hashlib.sha256(rules.encode()).hexdigest() == _READER_HASHES[name]


class AksaraSegmenter:
    def __init__(self, traditional: bool = False, settings: Settings = SETTINGS,
                 latin: Segmenter | None = None):
        self.traditional = traditional
        self.s = settings
        self.words = word_lists()["T" if traditional else "S"]
        self.lexicon = default()
        self.latin = latin or default_segmenter(traditional)
        read = self._candidate_reading if _can_reuse(traditional) else self._read
        self.read = lru_cache(maxsize=1 << 16)(read)
        self.cost = lru_cache(maxsize=1 << 16)(self._cost)

    def _read(self, aksara: str) -> str:
        return to_latin(KAKE.sub("\ua98f", aksara), self.traditional)

    def _candidate_reading(self, span: str) -> str:
        # Overlapping candidates share suffixes and prefixes. Bound recursion
        # even for an unsegmented document or a long run of combining marks.
        if 3 <= len(span) <= 3 * MAX_UNITS and AKSARA.fullmatch(span):
            if m := _REUSE.search(span):
                cut = m.end()
                return self.read(span[:cut]) + self.read(span[cut:])
        return self._read(span)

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
        # Starts are visited in order. Without a path from zero, a span can
        # neither win nor compete with a boundary in groups_by_cost.
        reachable = [False] * (n + 1)
        reachable[0] = True
        for a in range(n):
            if not reachable[a]:
                continue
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
                    reachable[b] = True
                    words.append((a, b) + best)
        forced = frozenset(i for i in range(1, n) if WORD_START.match(run, starts[i] - 1))
        groups = groups_by_cost(words, n, s, forced=forced)
        if not groups:
            return [(run, None)]
        out = []
        for group in groups:
            span = run[starts[group[0][0]] : starts[group[-1][1]]]
            if len(group) == 1:
                out.append((span, group[0][2]))
            elif found := self.cost(span):
                out.append((span, found[0]))
            else:  # words too close to call: together, each with its own letters
                pieces = []
                start = starts[group[0][0]]
                # Keep both copies with the preceding layar. An uncertain
                # cut before or inside the pair loses the r context that
                # lets the Traditional transform read just one consonant.
                protected = set()
                if self.traditional:
                    for m in AFTER_LAYAR.finditer(run, start, starts[group[-1][1]]):
                        # Some pairs (e.g. na) instead signal a word start.
                        if self.read(m[0]) == "r" + self.read(m[1]):
                            protected.update((m.start(1), m.end(1) + 1))
                for a, b, spelling, *_ in group:
                    end = starts[b]
                    if end in protected:
                        continue
                    if start != starts[a] or not spelling:
                        spelling = taling.respell(self.read(run[start:end]))
                    pieces.append(spelling)
                    start = end
                out.append((span, inside("".join(pieces))))
        return out

    def breaks(self, aksara: str) -> str:
        """The aksara with U+200B between the words found."""
        return AKSARA.sub(lambda m: "\u200b".join(joined(a, bool(w)) for a, w in self.split(m.group())),
                          aksara)

    def __call__(self, aksara: str) -> str:
        """The aksara read as Latin, with word spaces: U+200B between the words found, read by
        the transform, and each word known given its lexicon spelling."""
        return self._convert(unicodedata.normalize("NFC", aksara))

    def _convert(self, aksara: str, readings: Mapping[str, str] | None = None,
                 trace: list[Span] | None = None) -> str:
        """Read NFC text with optional per-call preferences and word positions."""
        out, last, offset = [], 0, 0
        for m in PASSTHROUGH.finditer(aksara):
            piece = self._read_text(aksara[last:m.start()], readings, trace, last, offset)
            out.append(piece)
            out.append(m.group())
            offset += len(piece) + len(m.group())
            last = m.end()
        out.append(self._read_text(aksara[last:], readings, trace, last, offset))
        return "".join(out)

    def _read_text(self, aksara: str, readings: Mapping[str, str] | None,
                   trace: list[Span] | None, source_base: int, output_base: int) -> str:
        if not aksara or aksara.isspace():
            return aksara
        words, pieces, last = [], [], 0
        starts = [] if trace is not None else None
        for m in AKSARA.finditer(aksara):
            pieces.append(aksara[last : m.start()])
            run = m.group()
            found = [(run, readings[run])] if readings and run in readings else self.split(run)
            if starts is not None:
                pos = source_base + m.start()
                for word, _ in found:
                    starts.append(pos)
                    pos += len(word)
            words += found
            pieces.append("\u200b".join(joined(a, bool(w)) for a, w in found))
            last = m.end()
        pieces.append(aksara[last:])
        read = self.read("".join(pieces))
        positions = [] if trace is not None else None
        spelled = self.spell(read, words, readings=readings, positions=positions)
        # Discard partial word positions if the transform cannot be aligned.
        # redouble only replaces a single space with a single hyphen.
        if spelled and trace is not None and positions is not None and starts is not None:
            for index, start, end, reason in positions:
                word, spelling = words[index]
                if reason == "spelling" and (entry := self.words.get(word)) and entry[2] == spelling:
                    reason = "lexicon"
                trace.append(Span(starts[index], starts[index] + len(word),
                                  output_base + start, output_base + end, reason))
        return self.latin.redouble(spelled or self.respell(read))

    def respell(self, read: str) -> str:
        return RUN.sub(lambda m: self.latin.hyphenate(taling.respell(m.group())), read)

    def spell(self, read: str, words: list[tuple[str, str | None]], *,
              readings: Mapping[str, str] | None = None,
              positions: list[tuple[int, int, int, str]] | None = None) -> str | None:
        """The reading with each known word in its lexicon spelling, and taling.respell on the
        others; None where the reading's words cannot be lined up with the aksara's."""
        tokens = list(RUN.finditer(read))
        out, last, t = [], 0, 0
        offset = 0
        for index, (aksara, spelled) in enumerate(words):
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
            if readings and aksara in readings:
                out.append(readings[aksara])
            elif spelled:
                word = self.latin.hyphenate(spelled)
                if written[0] == "\u02c6":  # swara where no capital can say it: kept
                    word = "\u02c6" + word
                elif written[0].isupper():
                    word = word[0].upper() + word[1:]
                out.append(word)
            else:
                out.append(self.respell(written))
            if positions is not None:
                offset += start - last
                reason = "spelling" if spelled else "transform"
                if readings and aksara in readings:
                    reason = "override"
                positions.append((index, offset, offset + len(out[-1]), reason))
                offset += len(out[-1])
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
