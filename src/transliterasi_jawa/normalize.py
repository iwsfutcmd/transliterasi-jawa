"""Javanese in any Latin spelling to standard PUJL.

People write Javanese in Latin letters in many ways: final *a* as they say it, *o* (*opo*,
*lungo*, *konco* for *apa*, *lunga*, *kanca*); *e* for all three e's, where PUJL writes *é* and *è*
for the taling vowels (*dheweke* for *dhèwèké*); the pre-1972 spelling (*djaman*, *tjara*,
*tahoen*); and the pepet marks of Dutch-era and philological text (*ê*, *ĕ*) or *å* for a. The
aksara need the standard spelling: *e* is pepet and *é* taling, and *a* and *o* are different
letters.

Each word is looked up by its letters alone (`lexicon.key`), and the variants of its spelling
that the sources write are weighed:

- **Letters.** The variants tried are the word with final *o* as *a* (and the *o* before it, if
  that ends a syllable too: *konco* → *kanca*), and the 1972 spelling of the old one. A word is
  respelled only if what it was written as is rare beside the respelling (`ratio`): *sego* (26)
  becomes *sega* (1,234), but *loro* stays *loro*, since both it and *lara* are common words.
  Capitalized words inside a sentence are names and keep their letters (*Soekarno*).
- **Accents.** The vowels then take the accents of the commonest spelling among texts that write
  accents (Wikimedia's counts, not Leipzig's): *dheweke* → *dhèwèké*, *seneng* stays *seneng*.
  A word the sources do not have keeps its letters, with *ê ĕ ə* written *e* and *å* *a*.

As with spaces, a word is changed only where the change is well defended; otherwise it is left as
written.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Container, Iterator, Mapping
from dataclasses import dataclass, field
from functools import cache

from transliterasi_jawa.lexicon import WORDS, compiled, key

WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[\u0300-\u036f]|['\u2019\u02bc](?=[^\W\d_]))*")
PUJL = re.compile(r"[a-zéè'\-]+")  # the letters a standard spelling may have
# Marks PUJL does not write, taken off: circumflex, breve, macron, ring, diaeresis (ê ĕ ā å…).
# é è (acute, grave) stay.
UNMARKED = re.compile("[\u0302\u0306\u0304\u030a\u0308]")


def fold(word: str) -> str:
    """The word in PUJL's letters: ê ĕ ə are pepet e, å is a, long marks go."""
    return unicodedata.normalize("NFC", UNMARKED.sub("", unicodedata.normalize("NFD", word))
                                 .replace("ə", "e").replace("Ə", "E"))


@dataclass(slots=True)
class Spellings:
    """The written forms of one word, with their counts."""

    counts: dict[str, int] = field(default_factory=dict)  # in Wikimedia text, which mostly writes accents
    total: int = 0  # in all the sources
    rw: frozenset[str] = frozenset()  # forms in Robson & Wibisono

    def best(self) -> str | None:
        """The standard spelling: the commonest accented form, unless the plain one is far
        commoner (then the vowels are pepet); Robson & Wibisono's when the counts say nothing."""
        forms = {w: n for w, n in self.counts.items() if PUJL.fullmatch(w)}
        plain = next((w for w in forms if not any(c in w for c in "éè")), None)
        accented = max((w for w in forms if w != plain), key=forms.get, default=None)
        # With no counts at all (two words of Robson & Wibisono's, dhedher and dhèdhèr), the
        # plain one, as the writer wrote it, stands.
        if accented and forms[accented] and forms[accented] >= ACCENT_SHARE * forms.get(plain, 0):
            return accented
        if plain and forms[plain]:
            return plain
        if len(self.rw) == 1:
            return next(iter(self.rw))
        return None

    def known(self) -> bool:
        return bool(self.rw) or self.total >= MIN_COUNT


ACCENT_SHARE = 0.3
ATTESTED = 3  # how often Wikimedia text must write a spelling with é or è for it to be kept
RIVAL = 5.0
MIN_COUNT = 20


@cache
def spellings() -> dict[str, Spellings]:
    out = defaultdict(Spellings)
    for source in ("wikimedia.tsv", "leipzig.tsv"):
        with (WORDS / source).open(encoding="utf-8") as lines:
            for line in lines:
                word, raw_count = line.split("\t")
                count = int(raw_count)
                s = out[key(word)]
                s.total += count
                if source == "wikimedia.tsv":
                    s.counts[word] = s.counts.get(word, 0) + count
    # Most keys have no dictionary form and share the empty frozenset.
    with (WORDS / "rw.txt").open(encoding="utf-8") as lines:
        for line in lines:
            word = line.rstrip("\n")
            if word == word.lower():
                s = out[key(word)]
                s.rw |= {word}
                s.counts.setdefault(word, 0)
    return dict(out)


@cache
def forms() -> Mapping[str, Spellings]:
    """Runtime lookups. Data preparation can still read spellings() in source order."""
    db = compiled()
    return db.forms if db is not None else spellings()


class MatchingKeys(Container[str]):
    """Evaluate a membership rule without scanning the entire spelling table."""

    def __init__(self, matches: Callable[[str, Spellings], bool]):
        self.matches = matches

    def __contains__(self, k: str) -> bool:
        s = forms().get(k)
        return s is not None and self.matches(k, s)


def matching_keys(matches: Callable[[str, Spellings], bool]) -> Container[str]:
    if compiled() is not None:
        return MatchingKeys(matches)
    return frozenset(k for k, s in spellings().items() if matches(k, s))


def final_a(k: str) -> list[str]:
    """Final o read as a, and the o before it too if it ends an open syllable or one closed by a
    nasal or liquid cluster (konco, monggo): the words a final-o spelling may stand for."""
    m = re.fullmatch(r"(.*?)([^aiueo]*)o", k)
    if not m or not m.group(2):
        return []
    stem = m.group(1) + m.group(2) + "a"
    out = [stem]
    m2 = re.fullmatch(r"(.*)o([^aiueo]+a)", stem)
    if m2:
        out.append(m2.group(1) + "a" + m2.group(2))
    return out


def modern(k: str) -> list[str]:
    """The 1972 spellings an old one may stand for: dj tj nj j sj ch oe → j c ny y sy kh u, and
    dj tj also d t with y (the old j), as in *sanadjan* (sanadyan) and *setja* (setya)."""
    k = k.replace("nj", "ny").replace("sj", "sy").replace("ch", "kh").replace("oe", "u")
    pieces = re.split(r"(dj|tj)", k)
    out = [""]
    for i, piece in enumerate(pieces):
        if i % 2:
            options = ["\0", "dy"] if piece == "dj" else ["c", "ty"]
        else:
            options = [piece.replace("j", "y")]
        out = [o + x for o in out for x in options][:16]
    return [o.replace("\0", "j") for o in out]


# Suffixes, as written and as PUJL writes them: -o for -a too (tukokno, jupukono).
SUFFIXES = sorted([
    ("nipun", "nipun"), ("ipun", "ipun"), ("kaken", "kaken"), ("aken", "aken"),
    ("kake", "kaké"), ("ake", "aké"), ("ane", "ané"), ("ana", "ana"), ("ono", "ana"),
    ("ne", "né"), ("na", "na"), ("no", "na"), ("ni", "ni"), ("an", "an"), ("ku", "ku"),
    ("mu", "mu"), ("e", "é"), ("a", "a"), ("o", "a"), ("i", "i"),
], key=lambda s: -len(s[0]))


@dataclass
class Change:
    written: str
    normal: str
    why: str  # "letters", "accents" (or other marks), "override", or "" for no change


class Normalizer:
    def __init__(self, ratio: float = 20.0):
        self.ratio = ratio
        self.forms = forms()

    def letters(self, k: str, old: bool, name: bool = False) -> str:
        """The word's letters, respelled if the evidence is strong. A name is respelled only
        into a word of Robson & Wibisono's (Djawa → Jawa, but not Soekarno → Sukarno)."""
        own = self.forms.get(k)
        own_count = own.total if own else 0
        if old or re.search(r"dj|tj|oe", k):
            # Old spelling: j is y (ajo is ayo, not aja); it did not write a as o.
            tries = modern(k)
        else:
            tries = final_a(k)
        found = sorted((self.forms[t].total, t) for t in tries
                       if t in self.forms and self.forms[t].known()
                       and (self.forms[t].rw or not name))
        if not found or found[-1][0] < self.ratio * max(own_count, 1):
            return k
        # Two readings (bolo: bola "ball" or bala "troops") need one to be far the commoner.
        if len(found) > 1 and found[-1][0] < RIVAL * found[-2][0]:
            return k
        return found[-1][1]

    def spell(self, k: str, old: bool, name: bool, capital: bool = False) -> tuple[str, str] | None:
        """The standard spelling of a word looked up by `k`, and its key; None if the sources
        do not know the word. An unknown word with a suffix is spelled as its stem and the
        suffix (*koncone* → *kancané*)."""
        new_k = self.letters(k, old, name or capital)
        s = self.forms.get(new_k)
        if s and (s.known() or new_k != k):
            return s.best() or new_k, new_k
        if name:
            return None
        if old or re.search(r"dj|tj|oe", k):
            # Splitting off a suffix must not choose between rival readings (wadja:
            # waja or wadya), or turn a modern j from dj into y on a second pass.
            variants = modern(k)
            attested = [v for v in variants if v in self.forms and self.forms[v].known()]
            if len(attested) > 1:
                # A capitalized derivative may have a dictionary stem. Require the
                # usual frequency and rival checks when two whole words compete.
                preferred = self.letters(k, old)
                return self.with_suffix(preferred, capital, modernized=True) if preferred != k else None
            readings = {found for v in attested or variants
                        if (found := self.with_suffix(v, capital, modernized=True))}
            return readings.pop() if len(readings) == 1 else None
        return self.with_suffix(k, capital)

    def with_suffix(self, k: str, capital: bool, modernized: bool = False) -> tuple[str, str] | None:
        """Spell a stem and its suffix. A modernized stem already has its final letters."""
        for suffix, standard in SUFFIXES:
            if not k.endswith(suffix) or len(k) - len(suffix) < 3:
                continue
            stem = k[: -len(suffix)]
            stem_k = stem if modernized else self.letters(stem, False, capital)
            st = self.forms.get(stem_k)
            if not st or not st.known():
                continue
            whole = stem_k + key(standard)
            # -o for -a after a stem whose last vowel is o is more likely the word's own final
            # -o, with the o before it (Tono, boro, sobo), than a suffix. A name may
            # also end in -o (Wilfredo). Require evidence for the whole word in either case.
            if suffix.endswith("o") and (capital or re.search(r"o[^aiueo]*$", stem)) and not (
                    whole in self.forms and self.forms[whole].known()):
                continue
            return (st.best() or stem_k) + standard, whole
        return None

    def word(self, written: str, name: bool, old: bool) -> Change:
        """`name`: capitalized inside a sentence. A capitalized word that starts one may be a
        name too, so it is respelled only into a word of Robson & Wibisono's (Monggo → Mangga,
        but not Wilfredo → Wilfreda)."""
        folded = fold(written)
        k = key(folded)
        found = self.spell(k, old, name, written[:1].isupper())
        spelled, new_k = found or (folded.lower(), k)
        # Accents the writer gave are kept where the spelling is attested: the sources give a
        # word's accents for text that has none (dheweke), not to correct one that has them
        # (akéh, not akèh; biasané, not biasane).
        own, s = folded.lower(), self.forms.get(k)
        if new_k == k and s and re.search("[éè]", own) and PUJL.fullmatch(own) and (
                own in s.rw or s.counts.get(own, 0) >= ATTESTED
                or (adds_accents(own, spelled) and not native(k))):
            spelled = own
        if "-" in spelled or "'" in spelled and "'" not in written:
            spelled = folded.lower() if new_k == k else new_k
        out = recase(spelled, written)
        why = "" if out == written else "letters" if new_k != k else "accents"
        return Change(written, out, why)

    def changes(self, text: str) -> list[tuple[int, int, Change]]:
        """Changes indexed in cleaned text, as in earlier releases."""
        return [item for item in self._decisions(clean(text)) if item[2].why]

    def _decisions(self, text: str, spellings: Mapping[str, str] | None = None
                   ) -> Iterator[tuple[int, int, Change]]:
        """Decide each word once, keeping the document's historical spelling context."""
        old = bool(re.search(r"\b\w*(dj|tj|oe)\w*\b", text.lower())) and any(
            any(m in self.forms for m in modern(key(w))) and key(w) not in self.forms
            for w in WORD.findall(text) if re.search(r"dj|tj|oe", w.lower()))
        for m in WORD.finditer(text):
            w = m.group()
            before = text[: m.start()].rstrip()
            initial = not before or before[-1] in ".!?:\"“‘(" or before.endswith("\n")
            name = w[0].isupper() and not initial
            for start, part in parts(w, m.start()):
                if spellings and part in spellings:
                    change = Change(part, spellings[part], "override")
                else:
                    change = self.word(part, name, old)
                yield start, start + len(part), change

    def __call__(self, text: str) -> str:
        return self._normalize(text)

    def _normalize(self, text: str, spellings: Mapping[str, str] | None = None) -> str:
        text = clean(text)
        pieces, at = [], 0
        for start, end, change in self._decisions(text, spellings):
            if not change.why:
                continue
            pieces += [text[at:start], change.normal]
            at = end
        return "".join(pieces) + text[at:]


def clean(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\u00ad", ""))


def native(k: str) -> bool:
    """Whether Robson & Wibisono have the word, or the root of it (*disebabaké*: *sebab*)."""
    from transliterasi_jawa import andhahan  # it reads the spellings here

    return k in andhahan.rw_words() or any(
        root in andhahan.rw_words() for _, root, *_ in andhahan.analyses(k))


def adds_accents(own: str, spelled: str) -> bool:
    """Whether the writer's spelling only adds é or è to the standard one. Where neither the
    word nor its root is Robson & Wibisono's (a loan: the sources know *neutron*, the writer
    wrote *néutron*), an accent given is not taken away; where one is, the dictionary's pepet
    stands (*disébabaké*, *Bélanda*: the writer's accent is a slip)."""
    return len(own) == len(spelled) and all(
        a == b or (b == "e" and a in "éè") for a, b in zip(own, spelled))


def parts(word: str, start: int):
    """A hyphenated word's parts (anak-anak, opo-opo), each with where it starts."""
    at = start
    for p in word.split("-"):
        if p:
            yield at, p
        at += len(p) + 1


def recase(spelled: str, written: str) -> str:
    if len(written) > 1 and written.isupper():
        return spelled.upper()
    if written[:1].isupper():
        return spelled[:1].upper() + spelled[1:]
    return spelled


@cache
def default_normalizer() -> Normalizer:
    return Normalizer()


def normalize(text: str) -> str:
    """Javanese in any Latin spelling, in standard PUJL."""
    return default_normalizer()(text)
