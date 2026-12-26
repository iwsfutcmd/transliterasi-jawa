"""A vowel after a, in aksara: ha, swara or dirga mure (KAJ pp. 73-76; p. 127, printed).

PUJL writes *mau*, *maaf* and *santai* with two vowels in a row; the aksara write the second in
one of three ways. Native words take ha, the glide KAJ calls *panglancar*, which the Latin does not
write (*mau* ꦩꦲꦸ, *saiki* ꦱꦲꦶꦏꦶ). Loans and names take swara (*maaf* ꦩꦄꦥ꦳꧀, *bait* ꦧꦆꦠ꧀) or, for
ai and au said as one syllable, dirga mure (*santai* ꦱꦤ꧀ꦠꦻ, *taulan* ꦠꦻꦴꦭꦤ꧀).

Native words are a closed class, loans and names an open one (the owner's reasoning), so ha is
for the words on a list, and swara or dirga mure for the rest:

- **The owner's decisions** (`katantra/words/jv/hiatus.tsv`: word, then `ha`, `swara` or `dirga`) come first.
- **The aksara texts** (`katantra/words/jv/aksara.tsv`): a word they write MIN_COUNT times or more takes what
  most of their spellings give it. Names too: a name the texts write with ha keeps ha, in both
  spellings (the owner's choice: *Israél* ꦆꦱꦿꦲꦺꦭ꧀).
- **Robson & Wibisono's words** take ha (*mau*, *taun*, *malaékat*).
- **A derived word** takes its root's (`andhahan.analyses`: *sa-wau-né*), and a vowel where a
  prefix or suffix meets the root is always ha (*ka-anggep*, *ka-donya-an*, KAJ p. 58: *bisa-a*).
- **Every other word** takes swara; ai and au take dirga mure where they close no syllable, by
  the Indonesian rule, at the end of the word or before a consonant and a vowel (*santai*,
  *trailer*, *taulan*), and swara before a final consonant (*ba-it*, *ka-in*).

Only a vowel after a is chosen here: after i, é and e the transforms write a ya glide, after u
and o a wa glide (*sosial*, *kualitas*), as KAJ mostly does. After a word's first a, only i and
u, which take the swara ꦍ and ꦎꦴ by the same rules (KAJ p. 7: *Airlangga*, *aurat*); the first a
itself is the initial vowel's (`annotate.py`).

The reader (`aksara_segment.py`) keeps such a swara inside its word: it puts U+2060 before a
swara inside a word it finds, and before one after a vowel in a run it finds no word in.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from functools import cache

from transliterasi_jawa import andhahan
from transliterasi_jawa.lexicon import WORDS, key

VOWELS = "aiueo"
KINDS = ("ha", "swara", "dirga")
MIN_COUNT = 2  # how often the texts must write a word for their spelling to count
DIGRAPHS = ("ng", "ny", "dh", "th")
DIRGA = {"i": "ꜽ", "u": "ꜷ"}  # ꜽ ꜷ, JGST's letters for dirga mure ai, au

Edit = tuple[int, str, int]  # (where in the word's key, letters put in, letters taken out)


def classify(jgst: str) -> str | None:
    """How a JGST spelling writes its first vowel after a: ha, swara or dirga mure."""
    if re.search("[ꜽꜷꜹ]", jgst):
        return "dirga"
    base = "".join(c for c in unicodedata.normalize("NFD", jgst.lower())
                   if not unicodedata.combining(c))
    m = re.search(r"a(h*)[aiueo]", base)
    if not m:
        return None
    return "ha" if m.group(1) else "swara"


@cache
def texts() -> dict[str, str]:
    """For each word with a vowel after a that the aksara texts write MIN_COUNT times or more,
    how most of their spellings write it."""
    from transliterasi_jawa.annotate import spellings
    out = {}
    for k, found in spellings().items():
        if not re.search("a[aiueo]", k):
            continue
        votes: Counter = Counter()
        for jgst, n in found.items():
            kind = classify(jgst)
            if kind:
                votes[kind] += n
        if votes:
            kind, n = votes.most_common(1)[0]
            if n >= MIN_COUNT and n > sum(votes.values()) / 2:
                out[k] = kind
    return out


@cache
def overrides() -> dict[str, str]:
    """The owner's decisions (`katantra/words/jv/hiatus.tsv`: word, then ha, swara or dirga; `#` starts a
    comment)."""
    out = {}
    path = WORDS / "hiatus.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].rstrip()
            if line:
                word, kind = (part.strip() for part in line.split("\t")[:2])
                if kind not in KINDS:
                    raise ValueError(f"hiatus.tsv: {word}: {kind!r} is not one of {KINDS}")
                out[key(word)] = kind
    return out


def known_kind(k: str) -> str | None:
    """What the owner, the texts or Robson & Wibisono say of the word `k`; None if none says."""
    return overrides().get(k) or texts().get(k) or ("ha" if k in andhahan.rw_words() else None)


def closes_no_syllable(k: str, at: int) -> bool:
    """Whether the ai or au at `at` is a diphthong by the Indonesian rule: at the end of the
    word, or before a consonant and a vowel or two consonants; not before a final consonant
    (ba-it, ka-in) or another vowel."""
    rest = k[at + 2 :]
    if not rest:
        return True
    if rest[0] in VOWELS or rest in DIGRAPHS or len(rest) == 1:
        return False
    return True


def default(k: str, at: int) -> str:
    """Swara, or dirga mure for an ai or au said as one syllable."""
    return "dirga" if k[at + 1] in "iu" and closes_no_syllable(k, at) else "swara"


def choices(k: str) -> list[tuple[int, str]]:
    """For each vowel after a in the word `k`: where the a is, and ha, swara or dirga."""
    # A word's first a too, before i or u: ai and au at the start of a word take the dirga
    # swara, ꦍ and ꦎꦴ, as inside one (KAJ p. 22, printed 7: Airlangga ꦍꦂꦭꦁꦒ, aurat ꦎꦴꦫꦠ꧀).
    found = [i for i in range(len(k) - 1) if k[i] == "a" and k[i + 1] in VOWELS
             and (i or k[1] in "iu")]
    if not found:
        return []
    kind = known_kind(k)
    if kind:
        return [(i, kind) for i in found]
    # A derived word: its root's, the longest root that is known; ha where root and affix meet.
    start, end, kind = 0, len(k), None
    best = None
    for prefix, root, written, first, second in andhahan.analyses(k):
        root_kind = known_kind(root)
        if root_kind and (best is None or len(root) > best[0]):
            best = (len(root), len(prefix), len(prefix) + len(written), root_kind)
    if best:
        _, start, end, kind = best
    return [(i, (kind or default(k, i)) if start <= i and i + 1 < end else "ha") for i in found]


def edits(word: str) -> list[Edit]:
    """The letters that ask the transforms for the word's ha, swara and dirga mure: ˆ before a
    swara (baˆit), ꜽ or ꜷ for ai or au with dirga mure (santꜽ), and h for a ha the Simplified
    transform would not write (aa, which it writes with swara)."""
    k = key(word)
    if len(k) < 2 or (word.isupper() and len(word) > 1):
        return []  # an abbreviation
    out = []
    for i, kind in choices(k):
        if kind == "dirga" and k[i + 1] in DIRGA:
            out.append((i, DIRGA[k[i + 1]], 2))
        elif kind in ("swara", "dirga"):
            out.append((i + 1, "ˆ", 0))
        elif k[i + 1] == "a":
            out.append((i + 1, "h", 0))
    return out


def apply(word: str, changes: list[Edit]) -> str:
    """The word with `changes` made, in its own letters (key positions mapped to the word's)."""
    word = unicodedata.normalize("NFC", word)
    k = key(word)
    letters = [i for i, c in enumerate(word) if key(c)]
    if len(letters) != len(k) or not changes:
        return word
    out = word
    for i, text, drop in sorted(changes, reverse=True):
        at = letters[i] if i < len(letters) else len(word)
        upto = letters[i + drop - 1] + 1 if drop else at
        caps = word[at : at + 1].isupper() and (drop or word[at - 1 : at].isupper())
        out = out[:at] + (text.upper() if caps else text) + out[upto:]
    return out


def respell(word: str, simplified: bool = False) -> str:
    """The word with the letters that ask for its ha, swara and dirga mure, and in Simplified the
    letters it adds at its suffixes (`andhahan`): *bait* → *baˆit*, *santai* → *santꜽ*."""
    ours = edits(word)
    k = key(word)
    # Traditional does not mark a suffix, but writes ha for -a after a glide (tawu-a ꦠꦮꦸꦲ)
    theirs = andhahan.edits(word) if simplified else (
        [(len(k) - 1, "h", 0)] if andhahan.glide_a(k) and not word[:1].isupper() else [])
    taken = {i for i, _, _ in theirs}
    return apply(word, theirs + [e for e in ours if e[0] not in taken and e[0] + 1 not in taken])
