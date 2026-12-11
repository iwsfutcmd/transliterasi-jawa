"""é or è for the taling vowels of Javanese read out of aksara.

Aksara write é and è alike, with taling (ꦺ). The transforms of cldr-rbt read it as è only where the
aksara show that its syllable closes a root or a word (a doubled consonant before a suffix, a
consonant before punctuation or the end), and as é elsewhere. Once the segmenter has found the
words, each takes the accents of its standard spelling (`normalize.Spellings.best`):

- a word the sources know takes its own: *kabupatén* → *kabupatèn*;
- any other word made of a known root and affixes takes the root's (`analyses`):
  *dipundékék* → *dipundèkèk* (dèkèk). A root's final é in an open syllable is è before -ni,
  -kaké and -kaken, and so is an é just before it: *duwé* → *duwèni*, *sepélé* →
  *disepèlèkaké*. (Wikimedia's standard spellings: before -ni 50 è, no é; -kaké 59 è, 1 é;
  -kaken 4 è, 1 é; but before -né 28 é, 1 è, and -an 27 é, no è.)

Only é and è change, and only where the aksara have taling: a word the sources spell with other
letters, or with pepet where the aksara have taling, keeps the transform's reading, as does a word
whose root is unknown.
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

from transliterasi_jawa.lexicon import key
from transliterasi_jawa.normalize import PUJL, spellings

TALING = "éèÉÈ"
VOWELS = "aiueoéè"

PREFIXES = ("dipun", "kapi", "kami", "pra", "dak", "tak", "kok", "di", "ka", "ke", "sa", "pa",
            "pi", "ma", "a")
# The nasal prefix, as written, and the root's first letter that it replaces ("": none).
NASAL = (("ny", ("s", "c", "")), ("ng", ("k", "")), ("m", ("p", "w", "")), ("n", ("t", "")))
SUFFIXES = ("nipun", "ipun", "kaken", "aken", "kaké", "aké", "ané", "ana", "né", "na", "ni", "an",
            "ku", "mu", "é", "a", "i", "en")
# Before these, a root's final é in an open syllable is è (duwèni, digawèkaké).
LAXING = ("ni", "kaké", "kaken")


@cache
def standards() -> dict[str, str]:
    """Each known word's standard spelling, by key."""
    out = {}
    for k, s in spellings().items():
        if s.known():
            best = s.best()
            if best and PUJL.fullmatch(best):
                out[k] = best
    return out


@cache
def roots() -> set[str]:
    """Robson & Wibisono's words, by key: the roots affixes are taken off to find."""
    return {k for k, s in spellings().items() if s.rw}


def standard(word: str) -> str | None:
    """The word's standard spelling, if the sources know it."""
    return standards().get(key(word))


def analyses(k: str) -> list[tuple[int, str, int, str]]:
    """Ways to read the word `k` as prefixes, a known root and a suffix: (letters of prefix, the
    root's key, letters of the root the prefix replaces, the suffix), longest root first."""
    std = standards()
    out = []
    for suffix in ("",) + SUFFIXES:
        sk = key(suffix)
        if not k.endswith(sk):
            continue
        body = k[: len(k) - len(sk)]
        starts = [(len(p), body[len(p) :], 0) for p in ("",) + PREFIXES if body.startswith(p)]
        for written, replaced in NASAL:
            if body.startswith(written):
                starts += [(len(written), r + body[len(written) :], len(r)) for r in replaced]
        for plen, root, skip in starts:
            if (plen or suffix) and len(root) >= 3 and root != k and root in std and root in roots():
                out.append((plen, root, skip, suffix))
    return sorted(out, key=lambda a: (-len(a[1]), -spellings()[a[1]].total))


def derive(word: str, root: str, plen: int, skip: int, suffix: str) -> str:
    """`word` spelled as the prefix it is written with, the root's standard spelling and the
    suffix."""
    spelled = std = standards()[root]
    if suffix in LAXING and std.endswith("é"):
        spelled = std[:-1] + "è"
        m = re.search(r"é(?=[^" + VOWELS + r"]*è$)", spelled)
        if m:
            spelled = spelled[: m.start()] + "è" + spelled[m.end() :]
    return word[:plen] + spelled[skip:] + suffix


def adopt(word: str, spelled: str) -> str:
    """`word` with the accents of `spelled` on its taling, where the letters are the same."""
    if len(word) != len(spelled) or key(word) != key(spelled):
        return word
    out = []
    for written, std in zip(word, spelled):
        if written in TALING and std in "éè":
            out.append(std.upper() if written.isupper() else std)
        else:
            out.append(written)
    return "".join(out)


def spelled(word: str) -> str | None:
    """The word's standard spelling: its own, or one made from its root and affixes."""
    own = standard(word)
    if own:
        return own
    k = key(word)
    for plen, root, skip, suffix in analyses(k):
        out = derive(word.lower(), root, plen, skip, suffix)
        if key(out) == k:
            return out
    return None


def respell(word: str) -> str:
    """The word with é or è on each taling, as its standard spelling has them."""
    word = unicodedata.normalize("NFC", word)
    if not any(c in TALING for c in word):
        return word
    found = spelled(word)
    if found:
        return adopt(word, found)
    # a word that starts with a vowel, with the ha the aksara write before it
    if len(word) > 2 and word[0] in "hH" and word[1].lower() in VOWELS:
        found = spelled(word[1:])
        if found:
            return word[0] + adopt(word[1:], found)
    return word
