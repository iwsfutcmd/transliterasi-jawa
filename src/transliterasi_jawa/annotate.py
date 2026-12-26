"""What PUJL does not write, and aksara do: murda, mahaprana, dirgha, swara.

PUJL writes *dharma* and *darma* alike and *Islam* as it writes *iku*, but the aksara a text uses
may differ: ꦣꦂꦩ with da mahaprana, ꦆꦱ꧀ꦭꦩ꧀ with swara i where *iku* is ꦲꦶꦏꦸ with ha. The rules
of *Tata Tulis Aksara Jawa* cannot know these; how aksara texts spell each word can.
`katantra/words/jv/aksara.tsv` (from `tools/aksara_spellings.py`) has each word's spellings in JGST, the
letter-for-letter Latin of the aksara.

- **Traditional.** Each word's JGST, as jv-Latn-t-jv-latn-m0-jgst spells it, takes the marks the
  texts mostly give it: murda and mahaprana letters (*ḳ g̣ c̣ j̣ ṇ ṭh ḍh p̣ ḅ ś ṣ jñ*), long
  vowels (*ā ī ū*), and swara for a word's first vowel. Only marks are added: a letter the rules
  choose (*ṇ* in *kaṇṭil*) is never taken away, and a word whose texts spell it otherwise in
  any other way (other letters) takes nothing from them. Ta and da mahaprana (ꦡ ꦣ) are not
  learned: the texts write them for tha and dha (ꦛ ꦝ, PUJL th dh), as a variant.
- **Simplified.** Only swara, as `ˆ` before the word: the texts' murda are not KAJ's Simplified
  murda, which is for names held in honour (KAJ pp. 4-5). Where a suffix meets its root, the
  letters Simplified writes there (`andhahan.py`: *tulissan*, *bisaha*).
- **A vowel after a** (both spellings): ha for native words, swara or dirga mure for loans and
  names (`hiatus.py`: *mau* ꦩꦲꦸ, *maˆaf* ꦩꦄꦥ꦳꧀, *santꜽ* ꦱꦤ꧀ꦠꦻ), but not in a word the texts give
  marks to in Traditional, whose spelling is theirs.
- **Murda for names** (both spellings), as the owner sets it in `katantra/words/jv/murda.tsv`: a revered name
  takes murda on every letter that has one (KAJ p. 4, c), an ordinary person's name on its first
  (p. 4, d), through the transforms' marks ʺ and ʹ. In Traditional, the texts' own marks for a word
  come first.
- **Names are written in aksara as they are said**, though the Latin keeps their spelling: the
  old spelling (*Soekarno*: *Sukarno*), and -o for the a that is said [ɔ] (*Prabowo*: *Prabawa*
  ꦥꦿꦧꦮ, *Joko Widodo*: *Jaka Widada*), where the aksara texts, or else Latin text, write the
  name with a far more often.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from functools import cache, lru_cache

from transliterasi_jawa import andhahan, hiatus
from transliterasi_jawa.lexicon import WORDS, compiled, key
from transliterasi_jawa.lexicon import default as default_lexicon
from transliterasi_jawa.normalize import WORD, final_a, native, recase
from transliterasi_jawa.transforms import JGST_TO_AKSARA, TO_AKSARA, TO_JGST, run

# A marked letter and the letter it marks, decomposed.
PLAIN = {
    "k\u0323": "k", "g\u0323": "g", "c\u0323": "c", "j\u0323": "j", "n\u0323": "n",
    "t\u0323h": "t\u0323", "d\u0323h": "d\u0323", "p\u0323": "p", "b\u0323": "b",
    "s\u0301": "s", "s\u0323": "s", "jn\u0303": "n\u0303", "a\u0304": "a", "i\u0304": "i",
    "u\u0304": "u",
}
VOWEL = re.compile("[aiueo\u00e9\u011b\u00f6]")
MIN_COUNT = 3
SHARE = 0.5
SWARA_SHARE = 2 / 3  # native words are written with ha; a swara must be the clear majority
RW_SWARA_SHARE = 3 / 4  # and three quarters at a word start for Robson & Wibisono's words (urang)
MIN_LETTERS = 4  # shorter "words" are mostly pieces of longer ones the segmenter cut


def letters(jgst: str) -> list[str]:
    """A JGST word's letters: base and marks, with th dh \u1e6dh \u1e0dh j\u00f1 as one letter."""
    s = unicodedata.normalize("NFD", jgst.lower())
    out: list[str] = []
    for c in s:
        if unicodedata.combining(c) and out:
            out[-1] += c
        elif c == "h" and out and out[-1] in ("t", "d", "t\u0323", "d\u0323"):
            out[-1] += c
        else:
            out.append(c)
    merged: list[str] = []
    for t in out:
        if merged and merged[-1] == "j" and t == "n\u0303":
            merged[-1] = "jn\u0303"
        else:
            merged.append(t)
    return merged


def plain(t: str) -> str:
    return PLAIN.get(t, t)


def swara(word: list[str]) -> list[str]:
    """The word with a ha before its first vowel left out (hislam → islam)."""
    if len(word) > 1 and word[0] == "h" and VOWEL.match(word[1]):
        return word[1:]
    return word


def canon(word: list[str]) -> tuple[list[str], list[list[int]]]:
    """The word's letters with spellings that differ only by convention made one: cecak and nga
    (old books write cecak inside a word, KAJ's Traditional only at its end), a doubled consonant
    and a single one. With, for each letter, where it was in `word`."""
    out: list[str] = []
    at: list[list[int]] = []
    for i, t in enumerate(word):
        t = "n\u0307" if t == "\u014b" else t
        if out and plain(t) == plain(out[-1]) and not VOWEL.match(plain(t)):
            at[-1].append(i)
            continue
        out.append(t)
        at.append([i])
    return out, at


def merge(default: str, found: str) -> str | None:
    """`default` with the marks of `found`, if the two are the same word but for marks and
    conventions (`canon`); else None. Marks are only added: a marked letter of `default` stays."""
    d, f = letters(default), letters(found)
    if len(d) > 1 and d[0] == "h" and VOWEL.match(d[1]) and f[:1] != ["h"]:
        d = d[1:]  # swara
    cd, where = canon(d)
    cf, _ = canon(f)
    if [plain(t) for t in cd] != [plain(t) for t in cf]:
        return None
    out = list(d)
    for t, g, positions in zip(cd, cf, where):
        if g in PLAIN and t == plain(t):
            for i in positions:
                out[i] = g
    return unicodedata.normalize("NFC", "".join(out))


@cache
def spellings() -> dict[str, Counter]:
    out: dict[str, Counter] = defaultdict(Counter)
    path = WORDS / "aksara.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            pujl, jgst, n = line.split("\t")
            out[key(pujl)][jgst] += int(n)
    return dict(out)


@lru_cache(maxsize=4096)
def readings(k: str) -> Counter:
    """JGST spellings in corpus order for a single Latin key."""
    db = compiled()
    if db is not None:
        return db.readings(k)
    return spellings().get(k, Counter())


@cache
def overrides() -> dict[str, str | None]:
    """The owner's decisions on learned marks (`katantra/words/jv/marks_override.tsv`: word, then the JGST to
    use, or `-` for none; `#` starts a comment)."""
    out: dict[str, str | None] = {}
    path = WORDS / "marks_override.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].rstrip()
            if line:
                word, jgst = line.split("\t")[:2]
                out[key(word)] = None if jgst.strip() == "-" else unicodedata.normalize("NFC", jgst.strip())
    return out


MURDA_MARK = {"revered": "\u02ba", "name": "\u02b9"}  # ʺ and ʹ, read by the transforms


@cache
def murda_classes() -> dict[str, str]:
    """The owner's murda for names (`katantra/words/jv/murda.tsv`: word, then `revered` for every letter that
    has a murda, or `name` for the first only; `#` starts a comment)."""
    out: dict[str, str] = {}
    path = WORDS / "murda.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].rstrip()
            if line:
                word, kind = line.split("\t")[:2]
                if kind.strip() not in MURDA_MARK:
                    raise ValueError(f"murda.tsv: {word}: {kind!r} is neither revered nor name")
                out[key(word)] = kind.strip()
                out[key(pronounced(word))] = kind.strip()  # Prabowo is written Prabawa
    return out


def murda_mark(pujl_word: str) -> str:
    """ʺ or ʹ for a capitalized word in `katantra/words/jv/murda.tsv`, else nothing: *budi* "mind" is not the
    name *Budi*."""
    if not pujl_word[:1].isupper():
        return ""
    kind = murda_classes().get(key(pujl_word))
    return MURDA_MARK[kind] if kind else ""


def marked(pujl_word: str) -> str | None:
    """The word's JGST with the marks its aksara texts mostly give it, or None if they give it
    none, or are too few or too divided to say. The owner's decisions (`overrides`) come first."""
    if key(pujl_word) in overrides():
        return overrides()[key(pujl_word)]
    return learned(pujl_word)


def learned(pujl_word: str) -> str | None:
    """`marked` as the texts alone have it."""
    found = readings(key(pujl_word))
    if not found or len(key(pujl_word)) < MIN_LETTERS:
        return None
    default = run(TO_JGST, pujl_word.lower())
    votes: Counter = Counter()
    for jgst, n in found.items():
        m = merge(default, jgst)
        if m is not None:
            votes[m] += n
    if not votes:
        return None
    best, n = votes.most_common(1)[0]
    if best == default or n < MIN_COUNT or n < SHARE * sum(votes.values()) \
            or n < SHARE / 2 * sum(found.values()):
        return None
    if VOWEL.match(best) and not VOWEL.match(default) and n < (
            RW_SWARA_SHARE if native(key(pujl_word)) else SWARA_SHARE) * sum(votes.values()):
        return None
    return best


def initial_swara(pujl_word: str) -> bool:
    """Whether a word that starts with a vowel takes swara there, as a loan or a name: not one
    the aksara texts write mostly with ha, nor one of Robson & Wibisono's, nor a derived word of
    one of their roots (the same reasoning as `hiatus`: Javanese words are a closed class, loans
    and names an open one). KAJ writes loans so (printed pp. 60-61: *akuarium*, *éugénol*
    \ua98c\ua988\ua992\ua9ba\ua9a4\ua9ba\ua9b4\ua9ad\ua9c0) and Javanese words with ha (*iku*)."""
    k = key(pujl_word)
    if len(k) < MIN_LETTERS or k[0] not in "aiueo" or k[:2] in ("aa", "ii", "uu") \
            or (pujl_word.isupper() and len(pujl_word) > 1) or k in overrides() \
            or pujl_word[:1] in "eE":
        # short: an affix (in, um, er); aa ii uu: the transforms' swara dirga; e: a pepet has no
        # swara of its own, and a loan's e is mostly an è written without its accent (*email*)
        return False
    rw = andhahan.rw_words()
    # with a- or ing- before a root, another prefix or none, and suffixes or none (a-klambi,
    # a-pa-parab, ing-ombé, ing-usada-nan)
    stems = [k[len(p) :] for p in ("ing", "a") if k.startswith(p) and len(k) - len(p) >= 3]
    stems = [k] + stems + [s[len(q) :] for s in stems for q in ("pa", "pi", "ka", "sa")
                           if s.startswith(q) and len(s) - len(q) >= 3]
    if any(stem in rw or andhahan.from_rules(stem) is not None
           or any(root in rw for _, root, *_ in andhahan.analyses(stem)) for stem in stems):
        return False  # Javanese: swara only as `learned` gives it (RW_SWARA_SHARE)
    found = readings(k)
    if found and sum(found.values()) >= hiatus.MIN_COUNT:
        bare = sum(n for j, n in found.items() if VOWEL.match(unicodedata.normalize("NFD", j)[:1]))
        return bare * 2 > sum(found.values())
    return True


A_SHARE = 10  # how many times more often the texts must write a name with a than with o
A_MIN = 3  # and how often at least, in aksara (in Latin, A_MIN * 10)


def aksara_count(k: str) -> int:
    return sum(readings(k).values())


def latin_count(k: str) -> int:
    entry = default_lexicon().get(k)
    return entry.count if entry else 0


def a_reading(k: str, aksara: bool = True, latin: bool = True) -> str | None:
    """The a-reading of a word ending in o (karto → karta), if the aksara texts write it far more
    often than the o (A_SHARE), or else Latin text does."""
    routes = ((aksara_count, A_MIN),) * aksara + ((latin_count, A_MIN * 10),) * latin
    for count, least in routes:
        own = count(k)
        found = [(count(c), c) for c in dict.fromkeys(final_a(k) + [k.replace("o", "a")])]
        found = [(n, c) for n, c in found if n >= least and n >= A_SHARE * own]
        if found:
            return max(found)[1]
    return None


ELEMENT_MIN = 4  # letters in a name element (karto, rejo), so that Tokyo is not tok + yo
ELEMENT_NAMES = 2  # names in the lexicon an element must be found in
# The prefix a name may put before an element: su- (Kartosuwiryo), and di- or wi- to give a
# second component of two vowels a third (Karta-dikrama, Citra-wiguna: Uhlenbeck 1969: 332).
ELEMENT_LEADS = ("su",)
SECOND_LEADS = ("di", "wi")
# Components that do not end in -a (Uhlenbeck 1969: 332): first Adi- and Mangun-, second -ningrat.
FIRST_PARTS = ("adi", "mangun")
LAST_PARTS = ("ningrat",)


def elements(k: str, allowed: frozenset[str] | None = None) -> list[tuple[str, str, str]] | None:
    """A name read as name elements, each ending in o and with its a-reading attested
    (Kartosuwiryo: karto, su + wiryo → karta, wirya), as (lead, element, reading), in as few
    elements as can be; None unless two or more different elements cover the whole word."""
    tail = next((t for t in LAST_PARTS if k.endswith(t) and len(k) > len(t)), None)
    if tail:
        k = k[: -len(tail)]
    if not k.endswith("o"):
        return None
    best: dict[int, list[tuple[str, str, str]]] = {0: []}
    for first in FIRST_PARTS:
        if k.startswith(first) and len(k) > len(first):
            best[len(first)] = [("", first, first)]
    ends = sorted(set(best) | {m.end() for m in re.finditer("o", k)})
    for j in ends:
        for i in ends:
            if i >= j or i not in best:
                continue
            piece = k[i:j]
            leads = ("",) + ELEMENT_LEADS + (SECOND_LEADS if i else ())
            for lead in leads:
                element = piece[len(lead):]
                if not piece.startswith(lead) or len(element) < ELEMENT_MIN or "o" in lead:
                    continue
                if allowed is not None and element not in allowed:
                    continue
                reading = a_reading(element)
                if reading:
                    found = best[i] + [(lead, element, reading)]
                    if j not in best or len(found) < len(best[j]):
                        best[j] = found
                    break
    out = best.get(len(k))
    if out and tail:
        out = out + [("", tail, tail)]
    # One element is the whole word; the same one twice is a reduplication (solo-solo).
    if not out or len(out) < 2 or len({e for _, e, _ in out}) < len(out):
        return None
    return out


@cache
def name_elements() -> frozenset[str]:
    """The elements found in ELEMENT_NAMES or more of the lexicon's words in -o: a chance piece of
    a foreign name (coro in Coronado, cino in Mendocino) is not."""
    found = defaultdict(set)
    for k in default_lexicon().entries:
        if k.isalpha() and k.endswith(("o",) + LAST_PARTS):
            for _, element, _ in elements(k) or ():
                found[element].add(k)
    return frozenset(e for e, names in found.items() if len(names) >= ELEMENT_NAMES)


def read_names(path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].rstrip()
            if line:
                word, said = line.split("\t")[:2]
                out[key(word)] = unicodedata.normalize("NFC", said.strip())
    return out


@cache
def names() -> tuple[dict[str, str], dict[str, str]]:
    """Names as they are said: the owner's (`katantra/words/jv/names.tsv`: the name as written, then as said,
    in PUJL; `#` starts a comment), and Javanese Wikipedia's (`katantra/words/jv/names_wikipedia.tsv`, from
    `tools/wikipedia_names.py`)."""
    return read_names(WORDS / "names.tsv"), read_names(WORDS / "names_wikipedia.tsv")


def pronounced(word: str) -> str:
    """A name as it is said, for aksara: the old spelling (Soekarno → Sukarno: dj tj oe → j c u,
    and j → y), and final -o for [ɔ], which PUJL writes a, with the o before it or every o
    (Prabowo → Prabawa, Widodo → Widada, Wonosobo → Wanasaba), where the aksara texts write the
    a far more often than the o (A_SHARE), or else Javanese Wikipedia does (Tobo → Taba,
    Cokroyasan → Cakrayasan), or else Latin text does; or else element by element, where every
    element is found in other names (Kartosuwiryo → Kartasuwirya, Diponegoro → Dipanegara). The
    owner's names come before all of these (Tjokroaminoto → Cakraaminata). Lowercase words, which
    the normalizer has seen to, and other words are returned as they are."""
    if not word[:1].isupper():
        return word
    out = word
    if re.search(r"dj|tj|oe", word, re.I):
        out = re.sub("(?i)oe", lambda m: "U" if m.group()[0].isupper() else "u", out)
        out = re.sub("(?i)tj", lambda m: "C" if m.group()[0].isupper() else "c", out)
        out = re.sub("(?i)dj", lambda m: "\0" if m.group()[0].isupper() else "\1", out)
        out = out.replace("j", "y").replace("J", "Y").replace("\0", "J").replace("\1", "j")
    owner, wikipedia = names()
    for said in (owner.get(key(word)), owner.get(key(out))):
        if said:
            return recase(said, out)
    k = out.lower()
    if k != key(out):
        return out
    best = k.endswith("o") and a_reading(k, latin=False)
    best = best or wikipedia.get(key(word)) or wikipedia.get(k)
    if not best and k.endswith(("o",) + LAST_PARTS):
        best = k.endswith("o") and a_reading(k, aksara=False)
        if not best:
            parts = elements(k, name_elements())
            best = "".join(lead + reading for lead, _, reading in parts) if parts else None
    return recase(best, out) if best else out


def to_aksara(pujl: str, traditional: bool = False) -> str:
    """PUJL to aksara, with the marks aksara texts give each word."""
    pujl = WORD.sub(lambda m: pronounced(m.group()), pujl)
    if not traditional:
        def marks(m: re.Match) -> str:
            w = m.group()
            j = marked(w)
            swara = (j and VOWEL.match(j) and not VOWEL.match(run(TO_JGST, w.lower()))) \
                or (not j and initial_swara(w))
            return murda_mark(w) + ("\u02c6" if swara else "") + hiatus.respell(w, simplified=True)
        return run(TO_AKSARA, WORD.sub(marks, pujl))
    # The texts' marks for a word come first; the owner's murda for names where they give none.
    jgst = run(TO_JGST, WORD.sub(lambda m: m.group() if marked(m.group())
                                 else murda_mark(m.group()) + ("\u02c6" if initial_swara(m.group())
                                                               else "") + hiatus.respell(m.group()),
                                 pujl))
    at = 0
    for m in WORD.finditer(pujl):
        better = marked(m.group())
        if not better:
            continue
        default = unicodedata.normalize("NFC", run(TO_JGST, m.group().lower()))
        found = re.compile(r"(?<![^\W\d_])" + re.escape(default) + r"(?![^\W\d_])").search(jgst, at)
        if found:
            jgst = jgst[: found.start()] + better + jgst[found.end():]
            at = found.start() + len(better)
    return run(JGST_TO_AKSARA, jgst)
