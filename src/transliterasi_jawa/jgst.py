"""Aksara to JGST, letter for letter, with the word spaces the segmenter finds in PUJL.

JGST writes every letter the aksara write: the ha of a word that starts with a vowel, a glide
between vowels, a consonant written twice at a suffix, cecak (ŋ) apart from nga (ṅ). The
segmenter reads the PUJL reading, which leaves those out; its spaces and hyphens are carried over
to the JGST at the same letters. The two are matched on their letters, JGST's folded to PUJL's
and h set aside; a space falls only where the letters on both sides of it match, so that where
the readings differ (a glide, a doubled consonant) no space is put rather than a wrong one. A
space before a word that starts with a vowel goes before its ha (haku haṛp).
"""

from __future__ import annotations

import difflib
import unicodedata

from transliterasi_jawa.andhahan import FOLD
from transliterasi_jawa.segment import segment
from transliterasi_jawa.transforms import run, to_latin, without_breaks

PANGKON = "/"  # a visible pangkon in JGST: part of its word (klumpukandŕum/blék)
SWARA = "\u02c6"  # the transforms' mark of a swara after a consonant (masˆagus)
SIMPLIFIED = "jv-Latn-t-jv-java-m0-jgst"     # Simplified aksara → JGST
TRADITIONAL = "jv-Latn-t-jv-java-m0-jgst-trad"  # Traditional aksara → JGST


def to_jgst(aksara: str, traditional: bool = False) -> str:
    """Aksara to JGST, as the transform gives it (no word spaces inside a run of aksara)."""
    return run(TRADITIONAL if traditional else SIMPLIFIED, without_breaks(aksara))


def units(text: str) -> list[tuple[int, int, str]]:
    """The letters of NFD `text`: (start, end, its letters as PUJL's skeleton: lower case, no
    accents, no h). A letter with its marks, and th dh ṭh ḍh jñ, are one unit."""
    out: list[tuple[int, int, str]] = []
    i = 0
    while i < len(text):
        c = text[i]
        if not c.isalpha() or c == SWARA:
            i += 1
            continue
        j = i + 1
        while j < len(text) and unicodedata.combining(text[j]):
            j += 1
        piece = text[i:j].lower()
        if out and out[-1][1] == i and piece == "h" and text[out[-1][0] : i].lower() in (
                "t", "d", "t\u0323", "d\u0323"):
            start = out.pop()[0]
            out.append((start, j, skeleton(text[start:j])))
        elif out and out[-1][1] == i and piece == "n\u0303" and text[out[-1][0] : i].lower() == "j":
            start = out.pop()[0]
            out.append((start, j, "ny"))
        else:
            out.append((i, j, skeleton(piece)))
        i = j
    return out


def skeleton(letter: str) -> str:
    letter = unicodedata.normalize("NFD", letter.lower())
    folded = FOLD.get(letter) or "".join(c for c in letter if not unicodedata.combining(c))
    return folded.replace("h", "") if folded not in ("dh", "th") else folded


def gaps(spaced: str) -> tuple[str, dict[int, str]]:
    """The segmented PUJL's skeleton, and the gap (space or hyphen) before each letter of it
    that follows a space or hyphen, or punctuation and a space (a pangkon read as a comma)."""
    text = unicodedata.normalize("NFD", spaced)
    letters, out, last, pending = "", {}, 0, None
    for start, end, s in units(text):
        gap = text[last:start] if letters else ""
        if gap in (" ", "-"):
            pending = gap  # before this letter, or before a ha the skeleton leaves out
        elif gap.endswith(" "):
            pending = " "  # after punctuation: where JGST has a visible pangkon (saṅět/ pak)
        if s:
            if pending:
                out[len(letters)] = pending
            letters += s
            pending = None
        last = end
    return letters, out


def project(jgst: str, spaced: str) -> str:
    """`jgst` with the spaces and hyphens of `spaced`, the same text segmented in PUJL."""
    text = unicodedata.normalize("NFD", jgst)
    target, where = gaps(spaced)
    us = units(text)
    letters, owner = "", []  # skeleton of jgst, and for each letter its unit
    for n, (_, _, s) in enumerate(us):
        for k in range(len(s)):
            letters += s[k]
            owner.append((n, k == 0))
    inserts: dict[int, str] = {}
    hyphens: set[int] = set()  # spaces the transform wrote, that the segmenter hyphenates

    def put(n: int, gap: str) -> None:
        """A gap before unit n, and before any ha just before it (haku haṛp)."""
        m = n
        while m > 0 and text[us[m - 1][0] : us[m - 1][1]] in ("h", "H") and us[m - 1][1] == us[m][0]:
            m -= 1
        at = us[m][0]
        if m and text[at - 1 : at] == SWARA and us[m - 1][1] == at - 1:  # masˆagus: mas ˆagus
            at -= 1
        if m and us[m - 1][1] == at:  # not already apart from the letter before
            inserts[at] = gap
        elif m and text[us[m - 1][1] : at].rstrip("\u200c") == PANGKON and gap == " ":
            inserts[at] = gap  # after a visible pangkon (haṛp/ kula)
        elif m and gap == "-" and text[us[m - 1][1] : at] == " ":  # bocaḥ bocaḥ: bocaḥ-bocaḥ
            hyphens.add(at - 1)

    matcher = difflib.SequenceMatcher(None, target, letters, autojunk=False)
    blocks = matcher.get_matching_blocks()
    for i1, j1, size in blocks:
        for p in range(i1 + 1, i1 + size):  # a gap with matching letters on both sides
            n, first = owner[j1 + p - i1]
            if p in where and first:
                put(n, where[p])
    for (i0, j0, size0), (i1, j1, _) in zip(blocks, blocks[1:]):
        # the a that the aksara write before a nasal and a consonant at the start of a word
        # (ꦲꦁꦒꦮꦺ haŋgawé: nggawé), between a gap and the word's letters
        if i0 + size0 == i1 and i1 in where and letters[j0 + size0 : j1] == "a":
            n, first = owner[j0 + size0]
            if first:
                put(n, where[i1])
    for at in sorted(set(inserts) | hyphens, reverse=True):
        if at in hyphens:
            text = text[:at] + "-" + text[at + 1 :]
        else:
            text = text[:at] + inserts[at] + text[at:]
    return unicodedata.normalize("NFC", text)


def transliterate(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to JGST, with word spaces."""
    spaced = segment(to_latin(aksara, traditional), traditional=traditional)
    return project(to_jgst(aksara, traditional), spaced)
