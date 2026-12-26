"""Where a suffix meets its root, as Simplified aksara write it (KAJ pp. 39-51).

PUJL writes a derived word (*tembung andhahan*) as it is said; Simplified aksara also show where
the root ends. A root's last consonant is written twice before a suffix that starts with a vowel
(*nacad-a* ꦤꦕꦢ꧀ꦢ, *pelem-é* ꦥꦼꦊꦩ꧀ꦩꦺ, *tulis-an* ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀, *lenggah-an* ꦊꦁꦒꦃꦲꦤ꧀), and so is the n
of -an before another suffix (*sa-cilik-an-é-a* ꦱꦕꦶꦭꦶꦏ꧀ꦏꦤ꧀ꦤꦺꦪ); -a after a vowel is written with
ha after a, and after i, é, u and o where the syllable already has the ya or wa that would join
them (*bisa-a* ꦧꦶꦱꦲ, *priyayi-a* ꦥꦿꦶꦪꦪꦶꦲ); after a vowel, with a prefix or infix, -i is -nni
(*nyuka-ni* ꦚꦸꦏꦤ꧀ꦤꦶ) and -an -nnan (*t-in-ampa-nan* ꦠꦶꦤꦩ꧀ꦥꦤ꧀ꦤꦤ꧀, *ka-sapo-nan*); -ana after a
vowel is -nnana (*tamba-nana* ꦠꦩ꧀ꦧꦤ꧀ꦤꦤ), but -nana with dak- and ko- (*dak-crita-nana*
ꦢꦏ꧀ꦕꦿꦶꦠꦤꦤ); -ana is one suffix, so only the root's consonant is doubled (*resik-ana* ꦉꦱꦶꦏ꧀ꦏꦤ,
not the n of -an and -a); -aké after a vowel is -kkaké (*nglinto-kaken* ꦔ꧀ꦭꦶꦤ꧀ꦠꦺꦴꦏ꧀ꦏꦏꦼꦤ꧀; most of
KAJ's examples write ha after the k, ꦲꦤ꧀ꦢꦢꦺꦏ꧀ꦲꦏꦺ, which the texts never do and which reads back
as a word break); ka- joins a root's first vowel (*k-apik-en* ꦏꦥꦶꦏ꧀ꦏꦼꦤ꧀, *k-ésuk-en*) and is ku-
before w (*ku-wajib-an* ꦏꦸꦮꦗꦶꦧ꧀ꦧꦤ꧀) and its -an takes a
root's last a (*k-amba-n-en* ꦏꦩ꧀ꦧꦤ꧀ꦤꦼꦤ꧀, *ka-bangsa-n-é*); pi- and pri- keep a root's ha (*pi-ala* ꦥꦶꦲꦭ). The root may
carry the infix -in- or -um- (*r-in-embug-ana* ꦫꦶꦤꦼꦩ꧀ꦧꦸꦒ꧀ꦒꦤ). Traditional spelling does none of this
(p. 124). This module writes those letters into the Latin (*nacadda*, *bisaha*), for
jv-Java-t-jv-latn to put into aksara.

Where a word's suffixes are, two sources say:

- **The rules above**, for a word made of a prefix, a root and suffixes (not a capitalized
  word, which may be a name: *Bangkalan*), the root a word of
  Robson & Wibisono's of two syllables or more that Wikimedia text writes 20 times or more (or
  at all, before -aké, -aken and -ipun, which are never part of a root: *nyoplok-aké*). Of
  several readings the longest root's is taken, and its own suffixes too (*gambar-an-é*). One
  syllable roots are left out (*ras-i* for *rasi*), and so is a bare -a or -i on a word Robson &
  Wibisono have whole (*antar-a* for *antara*, *mater-i*).
- **The aksara texts** (`katantra/words/jv/aksara.tsv`), for a word they write in the same letters but for
  these. Where a third of their spellings or more write a letter, they add it to a word the
  rules cannot take apart (*dhèwèk-é*: ꦝꦺꦮꦺꦏ꧀ꦏꦺ), or a ha between vowels the rules do not write
  (*di-hakon-i*); and where they write a word 10 times or more
  and never so, the rules' letter is not written (*sarana*, *kayata*, *wacana*; and a few that
  are suffixes, *kebon-é*, *kecamat-an*, but not written so in the texts). Many of the texts do
  not double at all, so that most do not is no sign. They cannot rule out the n of -i after a
  prefix, which the rules write whether the root ends in a vowel or in n (*di-tampa-ni*,
  *di-tampan-i*: ꦢꦶꦠꦩ꧀ꦥꦤ꧀ꦤꦶ); a root that is itself a nasal form counts as having one (*nampa*).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from functools import cache, lru_cache
from typing import Container, Iterable

from transliterasi_jawa.lexicon import DATA, WORDS, key
from transliterasi_jawa.normalize import forms, matching_keys
from transliterasi_jawa.transforms import TO_JGST, TRANSFORMS, run

VOWELS = "aiueo"
MIN_COUNT = 3     # how often the texts must write a letter for it to count
SHARE = 1 / 3     # and the share of the word's spellings that must
VETO_COUNT = 10   # how often the texts must write a word, never with a letter, to rule it out
ROOT_COUNT = 20
KE_AN_COUNT = 5  # how often Wikimedia text must write a ka-…-an word (kabangsan) not in R&W
# What may follow a doubled consonant: KAJ's suffixes (pp. 43-51), and -an or -en before one.
REST = re.compile(r"(?:an|en)?(?:a|e|i|ipun|aken|ake|ana|ane|ea)?")
PREFIXES = ("dipun", "kapi", "kami", "pri", "dak", "tak", "kok", "ing", "sak", "di", "ka", "ke",
            "ko", "sa", "se", "pa", "pi", "a", "")  # sak-, se-: sa- as said (sakdurungé, sedurungé)
# The prefixes of the person who acts (dak-, ko-): KAJ writes -ana after a vowel once with them
# (p. 68: dakcritanana; p. 69: kotampanana), twice without (tambanana, nyaponana).
PERSON = ("dak", "tak", "kok", "ko")
# Prefixes whose a joins a root's first vowel (KAJ p. 66: ka-ésuk-en késuken, ka-apik-en kapiken).
JOINING = ("ka",)
# The nasal prefix, as written, and the root's first letter that it replaces ("": none).
NASAL = (("ny", ("s", "c")), ("ng", ("k", "")), ("m", ("p", "w")), ("n", ("t",)),
         ("mb", ("b",)), ("nd", ("d",)), ("ng", ("g",)))
INFIXES = ("in", "um")  # seselan, after a root's first consonant
FIRST = ("an", "en", "")
SECOND = ("nipun", "ipun", "aken", "ake", "ana", "ane", "ea", "ne", "ni", "a", "e", "i", "")
# Suffixes that are never part of a root: any root of Robson & Wibisono's takes them, however
# rare (KAJ p. 70: coplok, nyoplok-kaké; p. 71: gepyok, kogepyok-kaké).
SURE = ("aken", "ake", "ipun")
DIGRAPHS = ("ng", "ny", "dh", "th")
# JGST letters in PUJL's (decomposed); any other letter is its base letter.
FOLD = {"d\u0323": "dh", "t\u0323": "th", "\u014b": "ng", "n\u0307": "ng", "n\u0303": "ny",
        "jn\u0303": "ny", "e\u030c": "e", "o\u0308": "eu", "r\u0323": "re", "l\u0323": "le",
        "r\u0323\u0304": "reu", "l\u0323\u0304": "leu"}

Where = list[tuple[int, str]]  # (where in the word's key, the letters put in there)


def fold(jgst: str) -> str:
    """A JGST spelling in PUJL's letters, as a key: ṅlakonni → nglakonni, lampaḥhé → lampahhe."""
    from transliterasi_jawa.annotate import letters
    out = []
    for t in letters(jgst):
        t = unicodedata.normalize("NFD", t)
        out.append(FOLD.get(t) or "".join(c for c in t if not unicodedata.combining(c)))
    return "".join(out).lower()


def insertions(plain: str, found: str) -> Where | None:
    """Where `found` has the letters of `plain` and these besides: a consonant written twice
    before a vowel, or ha, ya or wa between two vowels; None if it differs otherwise."""
    i = j = 0
    out = []
    while j < len(found):
        if i < len(plain) and plain[i] == found[j]:
            i, j = i + 1, j + 1
            continue
        after = plain[i : i + 1]
        twice = next((d for d in DIGRAPHS if found.startswith(d, j) and plain[i - 2 : i] == d),
                     found[j] if plain[i - 1 : i] == found[j] else None)
        if twice and twice[0] not in VOWELS and after and after in VOWELS:
            out.append((i, twice))
            j += len(twice)
        elif found[j] in "hyw" and i and plain[i - 1] in VOWELS and after and after in VOWELS:
            out.append((i, found[j]))
            j += 1
        else:
            return None
    return out if i == len(plain) else None


def allowed(k: str, at: int, letter: str) -> bool:
    """Whether KAJ writes `letter` there: ha, ya or wa between vowels, or a consonant doubled
    before a suffix (not before -ing, which the texts also double: damělliŋ). Not the n of -né
    and -nipun after a word that ends in a vowel, which is written once (KAJ p. 45: regané;
    the texts often double it, nyawanné)."""
    if letter in "hyw" and k[at - 1 : at] in tuple(VOWELS):
        return True
    if letter == "n" and k[at:] in ("e", "ipun") and k[at - 2 : at - 1] in tuple(VOWELS) \
            and k[: at - 1] in known() and not (k[:at] in roots() and k[: at - 1] not in roots()):
        return False  # but sabun-é (KAJ p. 32), where sabun is a root and sabu is not
    for ending in ("ne", "nipun"):  # biasa-né, which some texts double as bias-an-é
        if k.endswith(ending) and k[at:].startswith("an") and k[: -len(ending)] in known() \
                and k[-len(ending) - 1] in VOWELS:
            return False
    return bool(REST.fullmatch(k[at:]))


def defaults_header() -> str:
    """Identify the inputs independently of the checkout's line endings."""
    digest = hashlib.sha256()
    for path in (WORDS / "aksara.tsv", TRANSFORMS / f"{TO_JGST}.xml"):
        digest.update(path.read_text(encoding="utf-8").encode("utf-8"))
    return "# sha256 " + digest.hexdigest()


def build_defaults(words: Iterable[str]) -> dict[str, str]:
    """Only words whose default JGST spelling folds to something other than the key."""
    return {k: d for k in words if (d := fold(run(TO_JGST, k))) != k}


def _defaults(words: Iterable[str] | None = None) -> dict[str, str]:
    path = DATA / "jgst_defaults.tsv"
    if path.is_file():
        with path.open(encoding="utf-8") as f:
            if f.readline().rstrip() == defaults_header():
                return dict(line.rstrip("\n").split("\t") for line in f)
    # A changed corpus or custom CLDR_RBT must use its own default spellings.
    if words is None:
        from transliterasi_jawa.annotate import spellings
        words = spellings()
    return build_defaults(words)


_default_spellings = cache(_defaults)


@lru_cache(maxsize=4096)
def _text_counts(k: str) -> tuple[int, Counter]:
    """Count insertions only for the word being written."""
    from transliterasi_jawa.annotate import readings
    found = readings(k)
    if not found:
        return 0, Counter()
    default = _default_spellings().get(k, k)
    initial = default == "h" + k  # the ha the aksara write before a word's first vowel
    if not initial and default != k:
        return 0, Counter()
    total, letters = 0, Counter()
    for jgst, n in found.items():
        f = fold(jgst)
        f = f[1:] if initial and f.startswith("h") else f
        where = insertions(k, f)
        if where is not None:
            total += n
            letters.update({w: n for w in where})
    return total, letters


@cache
def texts() -> dict[str, tuple[int, Counter]]:
    """The complete insertion counts for corpus analysis tools."""
    from transliterasi_jawa.annotate import spellings
    return {k: counts for k in spellings() if (counts := _text_counts(k))[0]}


def from_texts(k: str) -> Where:
    """The letters the texts write at the word's suffixes, in a third of its spellings or more:
    a doubled consonant only after a known word of two syllables or more (after a prefix), so
    not the old spellings of whole words (*ꦠꦤ꧀ꦤ* tana)."""
    total, letters = _text_counts(k)
    return [(at, c) for (at, c), n in letters.items()
            if n >= MIN_COUNT and n >= SHARE * total and allowed(k, at, c)
            and (k[at - 1] in VOWELS or any(
                k.startswith(p) and k[len(p) : at] in known()
                and sum(v in VOWELS for v in k[len(p) : at]) >= 2 for p in PREFIXES))]


def ruled_out(k: str, where: tuple[int, str]) -> bool:
    """Whether the texts write the word often, and never with this letter, where the rules'
    parse is weakest: a lone -a or -i, after no prefix or a nasal one (kayata, karasa, materi:
    words of their own more likely than kayat-a). Elsewhere KAJ's rule stands, whatever the
    texts do (ke-camat-an, di-tepung-i, katresnan-é)."""
    at, _ = where
    if k[at:] not in ("a", "i") or any(
            prefix and prefix not in dict(NASAL) and len(prefix) + len(written) == at
            and root in roots() for prefix, root, written, *_ in analyses(k)):
        return False
    total, letters = _text_counts(k)
    return total >= VETO_COUNT and not letters[where]


@cache
def roots() -> Container[str]:
    return matching_keys(lambda k, s: bool(s.rw) and s.total >= ROOT_COUNT
                         and sum(c in VOWELS for c in k) >= 2)


@cache
def known() -> Container[str]:
    return matching_keys(lambda k, s: s.known())


@cache
def attested() -> Container[str]:
    """Robson & Wibisono's words that Wikimedia text writes at all."""
    return matching_keys(lambda k, s: bool(s.rw and s.total))


@cache
def rw_words() -> Container[str]:
    return matching_keys(lambda k, s: bool(s.rw))


def loan(k: str) -> bool:
    s = forms().get(k)
    return bool(s and not s.rw and s.total >= ROOT_COUNT)


def unreduced(k: str) -> bool:
    """Whether a word said with a pepet or a prefix's vowel left out is written in full too: a
    word of Robson & Wibisono's or one Wikimedia text writes 5 times or more (katerangan for
    katrangan, selawase for slawase)."""
    s = forms().get(k)
    return bool(s and (s.rw or s.total >= KE_AN_COUNT))


def short_u(written: str, first: str, second: str) -> bool:
    """Whether written is a root that starts with uw said without its u (uwis: wis, sawisé;
    uwong: wong, wongé), before -é or -ipun: where the short form is itself a word of Robson &
    Wibisono's that Wikimedia text writes often (not wal-é, kawasan, wangi)."""
    if first or second not in ("e", "ipun") or not written.startswith("w"):
        return False
    s = forms().get(written)
    return bool(s and s.rw and s.total >= ROOT_COUNT)


def word_inside(k: str, body: str) -> bool:
    """Whether a stem of k shorter than body, before a suffix, is a word Wikimedia text writes
    often."""
    for first in FIRST:
        for second in SECOND:
            suffix = first + second
            if suffix and k.endswith(suffix) and len(k) - len(suffix) < len(body):
                s = forms().get(k[: len(k) - len(suffix)])
                if s and s.total >= ROOT_COUNT:
                    return True
    return False


def analyses(k: str):
    """(prefix, the root's key, the root as written in the word, first suffix, second suffix)."""
    for first in FIRST:
        for second in SECOND:
            suffix = first + second
            if not suffix or not k.endswith(suffix):
                continue
            body = k[: len(k) - len(suffix)]
            for prefix in PREFIXES:
                if body.startswith(prefix):
                    written = body[len(prefix) :]
                    yield prefix, written, written, first, second
                    if short_u(written, first, second):
                        yield prefix, "u" + written, written, first, second
                    if prefix and written[1:2] in ("r", "l") and written[:1] not in tuple(VOWELS) \
                            and unreduced(prefix + written[0] + "e" + written[1:] + suffix):
                        # a root's pepet unsaid after a prefix: ka-t(e)rang-an, sa-j(e)ro-né
                        yield prefix, written[0] + "e" + written[1:], written, first, second
            for prefix in ("sa", "se", "pa", "pe"):
                if body[:1] == prefix[0] and body[1:2] in ("r", "l") \
                        and unreduced(prefix + k[1:]):
                    # a prefix's vowel unsaid before r or l: s(e)-lawas-é, p(a)-latar-an
                    yield body[0], body[1:], body[1:], first, second
            for c in DIGRAPHS + tuple(body[:1]):
                # dwipurwa, the root's first consonant and pepet: be-bareng-an, we-wates-an,
                # te-tandhing-an. Not a nasal (me-miring-i is a nasal prefix, ne-nunggon-i
                # one more), nor a word Robson & Wibisono have whole, nor where a shorter
                # stem of the word is one Wikimedia text writes often (tetep-aken, not
                # te-tepak-en).
                if body.startswith(c + "e" + c) and c not in VOWELS \
                        and c not in ("m", "n", "ny", "ng") \
                        and body not in rw_words() and not word_inside(k, body):
                    yield body[: len(c) + 1], body[len(c) + 1 :], body[len(c) + 1 :], first, second
            if body.startswith("kuw"):  # ka- before w: ku-wajib-an (KAJ p. 65)
                yield "ku", body[2:], body[2:], first, second
            for prefix in JOINING:
                # ka-apik-en: kapiken; ka-ésuk-en: késuken (KAJ p. 66); the root is written from
                # the joined vowel on. Not a word Wikimedia text writes often that Robson &
                # Wibisono do not have, a loan more likely than ka- and a root (kawasan, kolera).
                if body[: len(prefix) - 1] == prefix[:-1] and body[len(prefix) - 1 : len(prefix)] \
                        in tuple(VOWELS) and not loan(k):
                    written = body[len(prefix) - 1 :]
                    for root in {written, {"e": "i", "o": "u"}.get(written[0], written[0])
                                 + written[1:]}:
                        yield prefix[:-1], root, written, first, second
            if body[1:3] in INFIXES and body[:1] not in tuple(VOWELS):
                yield "", body[0] + body[3:], body, first, second  # r-in-embug-ana, KAJ p. 69
            for pa in ("", "pa", "pe"):
                # the nasal prefix, and after pa- or pe- in a noun with -an or -en
                # (pa-ng-adil-an, pe-m-bangun-an), not alone (pangan, pamit)
                for written, replaced in NASAL:
                    if body.startswith(pa + written) and (first or not pa):
                        rest = body[len(pa + written) :]
                        for r in replaced:
                            yield pa + written, r + rest, rest, first, second


@lru_cache(maxsize=1 << 16)
def from_rules(k: str) -> Where | None:
    """KAJ's letters for a word made of a known root and suffixes; None if it is not one."""
    best = vowel = None
    for prefix, root, written, first, second in analyses(k):
        if second in ("ake", "aken") and not first and root.endswith("k") \
                and root[-2:-1] in tuple(VOWELS):
            # -aké after a vowel: -kaké, its k written twice (KAJ p. 70: nglintokkaken; the
            # texts: didadékkaké, dilakokkaké), as the n of -ni, -ana and -an after a vowel
            # (nyukanni, tambannana, tinampannan); the root's last i and u are è and o before it.
            # Where no root ends in the k (ngundhak-kaké). KAJ's other rows write the k with ha
            # (pp. 70-71: ndadékhaké, nukokhaké), which reads back as a word break; the texts
            # never do.
            stem = root[:-1]
            for r in {stem, stem[:-1] + "i" if stem.endswith("e") else stem,
                      stem[:-1] + "u" if stem.endswith("o") else stem}:
                if r in roots() and (vowel is None or len(r) > len(vowel[0])):
                    vowel = (r, [(len(prefix) + len(written), "k")])
    for prefix, root, written, first, second in analyses(k):
        # a rare root before -aké, -aken, -ipun only where no root of the word ends in a vowel
        # (nyata-kaké, not nyatak-aké)
        circumfix = root not in roots() and ke_an(prefix, root) and first != "an" \
            and (first or second != "a")  # not -a alone: ka-laksana, katana
        if (root not in roots() and not circumfix
                and not (second in SURE and not first and root in attested()
                                         and vowel is None
                                         and sum(c in VOWELS for c in root) >= 2)) \
                or (best and len(root) <= len(best[0])):
            continue
        if not first and second in ("e", "ipun") and root.endswith("n") and not circumfix \
                and root[:-1] in roots() and root[-2] in VOWELS \
                and forms()[root[:-1]].total > forms()[root].total:
            # -né after a root that ends in a vowel, its n written once (KAJ p. 45), where both
            # are roots and that one is the commoner word (sa-jero-né, sa-teka-né, not
            # sa-jeron-é; but mudun-é, sa-taun-é, pa-mangan-é; sabun-é, p. 32)
            continue
        if (first == "an" and second == "a") or (
                not first and second == "a" and root.endswith("an") and root[:-2] in roots()):
            continue  # -ana is one suffix (KAJ pp. 67-69: resik-kana, golèk-kana, not -kan-na)
        suffix = first + second
        last = next((d for d in DIGRAPHS if root.endswith(d)), root[-1])
        if suffix in ("a", "i") and last not in VOWELS and k in rw_words() and (
                suffix == "a" or prefix in ("k", "ku") or not prefix and written == root):
            # a word of its own: antara, materi, and with -a after what looks like a prefix
            # (kalima, kusuma, ngulama) or -i after ka- joined or ku- (kuwali); but -i after
            # another prefix, a nasal or an infix makes a verb, which Robson & Wibisono list
            # as a word too (m-wiwit-i, ng-alam-i)
            continue
        at = len(prefix) + len(written)
        out = []
        if prefix in ("pi", "pri") and root[0] in VOWELS:
            out.append((len(prefix), "h"))  # pi-ala, KAJ p. 40
        if written == root and not circumfix:
            out += [(len(prefix) + i, c) for i, c in from_rules(root) or []]  # gambar-an-é
        if suffix[0] not in VOWELS and (last not in VOWELS or first):
            continue  # -né, -nipun, -ni after a vowel only: biasa-né, not bias-an-é
        if suffix == "ni" and (prefix or nasal_form(root)):
            # -i after a vowel, with a prefix: nyuka-nni (KAJ p. 46); a root that is itself a
            # nasal form counts (nampa, n-tampa: nampanni)
            out.append((at + 1, "n"))
        if last not in VOWELS and suffix[0] in VOWELS:
            out.append((at, last))  # nacad-a
        elif last in VOWELS and suffix == "a":
            onset = re.search(r"([^aiueo]*)[aiueo]$", root).group(1)
            glide = {"a": "", "i": "y", "e": "y", "u": "w", "o": "w"}[last]
            if not glide or onset.endswith(glide):
                out.append((at, "h"))  # bisa-a, priyayi-a
        if first and second[:1] in tuple(VOWELS):
            out.append((at + len(first), "n"))  # sa-cilik-an-é
        best = (root, out)
    best = best or vowel
    for prefix in ("pri", "pi"):
        if best is None and k.startswith(prefix) and k[len(prefix) :] in roots() \
                and k[len(prefix)] in VOWELS:
            best = (k[len(prefix) :], [(len(prefix), "h")])  # pi-ala, KAJ p. 40
    if best is None and k.endswith("nan"):
        # -an after a vowel, with a prefix or infix: -nan in PUJL, -nnan in Simplified (KAJ p. 58:
        # tinampanan, ingusadanan; p. 62: kasaponan; the root's last u and i are o and è)
        for prefix, root, written, first, second in analyses(k[:-3] + "an"):
            if first != "an" or second or not (prefix or written != root):
                continue
            for r in {root, root[:-1] + "u" if root.endswith("o") else root,
                      root[:-1] + "i" if root.endswith("e") else root}:
                if r in roots() and r[-1] in VOWELS and (best is None or len(r) > len(best[0])):
                    best = (r, [(len(k) - 2, "n")])
    if best is None and k.endswith("nana"):
        # -ana after a vowel: -nana in PUJL, -nnana in Simplified (KAJ p. 67: tambanana,
        # balènana; p. 68: nyaponana; the root's last u and i are o and è before it).
        for prefix, root, written, first, second in analyses(k[:-4] + "a"):
            if first or second != "a" or prefix in PERSON:
                continue
            for r in {root, root[:-1] + "u" if root.endswith("o") else root,
                      root[:-1] + "i" if root.endswith("e") else root}:
                if r in roots() and r[-1] in VOWELS and (best is None or len(r) > len(best[0])):
                    best = (r, [(len(k) - 3, "n")])
    if best is None and k.endswith("ni"):
        # -i after a vowel, with a prefix: -ni in PUJL, -nni in Simplified (KAJ p. 46: nyukani,
        # ditampani, nglakoni, mbathèni); the root's last u and i are o and è before it.
        for prefix, root, written, first, second in analyses(k[:-2] + "a"):
            if not prefix or first or second != "a":
                continue
            for r in {root, root[:-1] + "u" if root.endswith("o") else root,
                      root[:-1] + "i" if root.endswith("e") else root}:
                if r in roots() and r[-1] in VOWELS and (best is None or len(r) > len(best[0])):
                    best = (r, [(len(k) - 1, "n")])
    if best is None and glide_a(k):
        best = (k[:-1], [(len(k) - 1, "h")])
    return best[1] if best else None


def ke_an(prefix: str, root: str) -> bool:
    """Whether `root` after ka- or ke- is a root that ends in a with -an joined to it: the
    circumfix ka-…-an, whose -an takes a root's last a (KAJ p. 52: k-amba-n, kambanen; kedawan,
    from dawa), so that a suffix after it doubles the n as after any closed root."""
    if prefix not in ("ka", "ke", "k") or not root.endswith("an") or len(root) < 4 \
            or root[-3] in VOWELS or root[:-2] + "a" not in roots():
        return False
    s = forms().get(prefix + root)  # the ka-…-an word itself, written: kamban, kabangsan
    return bool(s and (s.rw or s.total >= KE_AN_COUNT))


def glide_a(k: str) -> bool:
    """Whether the word ends in -a after a vowel whose syllable has the glide already: ha there,
    in both systems, whether or not the root is known (KAJ p. 105: tawu-a ꦠꦮꦸꦲ, nyuwowo-a
    ꦚꦸꦮꦺꦴꦮꦺꦴꦲ, but mlebu-a ꦩ꧀ꦭꦼꦧꦸꦮ; p. 44: priyayi-a ꦥꦿꦶꦪꦪꦶꦲ); no root ends so."""
    return bool(re.search(r"(?:w[uo]|y[iée])a$", k)) and len(k) >= 5 \
        and sum(c in VOWELS for c in k[:-1]) >= 2


def nasal_form(r: str) -> bool:
    """Whether the word `r` is a root with the nasal prefix: *nampa* (n-tampa), *mangan*."""
    return any(r.startswith(w) and x + r[len(w) :] in roots() for w, rs in NASAL for x in rs)


def prefixed_ni(k: str) -> bool:
    """Whether the word is a prefix, a known root and -i, the n before it written twice whatever
    the root (KAJ p. 46: di-tampa-ni and di-tampan-i are both ditampanni)."""
    for prefix, root, written, first, second in analyses(k):
        if first or root not in roots() or not (prefix or nasal_form(root)):
            continue
        if (second == "ni" and root[-1] in VOWELS) or (second == "i" and root.endswith("n")):
            return True
    return False


def where(k: str, rules: bool = True) -> Where:
    """The letters Simplified aksara add to the word `k` at its suffixes; `rules`: from the
    rules too, not only the texts."""
    ruled = from_rules(k) if rules else None
    # The texts cannot rule out the n of -i after a prefix: the rules write it for either root.
    out = {w for w in ruled or [] if allowed(k, *w) and (not ruled_out(k, w) or (
        w == (len(k) - 1, "n") and k.endswith("ni") and prefixed_ni(k)))}
    # The texts add letters where the rules find no root and suffixes (dhèwèk-é), and a ha or
    # glide between vowels (di-hakon-i); where the rules do, theirs stand (biasa-né, which some
    # texts double as bias-an-é).
    out |= {w for w in from_texts(k)
            if (ruled is None or k[w[0] - 1] in VOWELS) and w[0] not in {i for i, _ in out}}
    return sorted(out)


def edits(word: str) -> list[tuple[int, str, int]]:
    """`where` for a word as written, as (where in its key, letters put in, none taken out)."""
    word = unicodedata.normalize("NFC", word)
    k = key(word)
    if len(k) < 4 or len([c for c in word if key(c)]) != len(k):
        return []
    # A capitalized word may be a name (Bangkalan), not a root and suffixes: only the texts.
    return [(i, c, 0) for i, c in where(k, rules=not word[:1].isupper())]


def respell(word: str) -> str:
    """The word with the letters Simplified aksara add at its suffixes: *tulisan* → *tulissan*."""
    word = unicodedata.normalize("NFC", word)
    k = key(word)
    letters = [i for i, c in enumerate(word) if key(c)]
    if len(letters) != len(k) or len(k) < 4:
        return word
    out = word
    # A capitalized word may be a name (Bangkalan), not a root and suffixes: only the texts.
    for i, c in sorted(where(k, rules=not word[:1].isupper()), reverse=True):
        at = letters[i] if i < len(letters) else len(word)
        caps = word[at - 1 : at].isupper() and word[at : at + 1].isupper()
        out = out[:at] + (c.upper() if caps else c) + out[at:]
    return out
