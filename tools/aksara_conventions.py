"""The conventions aksara writers choose between, as counts, and aksara with all of them set aside.

`neutral` folds aksara so that two spellings of a word that differ only by convention are the
same: what is left is the substance (the letters, the vowels, where syllables close). `count`
tells, for one word's aksara (and its PUJL, where the choice depends on how it is said), which
side of each convention it takes. compare_bennylin.py uses both on the held-out Wikisource and
Wikipedia words, kaj_conformance.py on the examples of KAJ 2021.

The conventions (KAJ 2021 is the Kongres Aksara Jawa I rules; Simplified S, Traditional T):

- nc, nj with nya or na: KAJ writes na (ꦤ꧀ꦕ), older books and Benny Lin nya (ꦚ꧀ꦕ);
- a word-initial nasal before a stop with ha: KAJ ꦲꦩ꧀ꦧꦺꦴꦏ꧀, ꦲꦁꦒꦮ; older books ꦩ꧀ꦧꦺꦴꦏ꧀, ꦔ꧀ꦒꦮ;
- ng, r and h closing a syllable before a consonant as cecak, layar, wignyan (ꦁ ꦂ ꦃ) or as
  nga, ra, ha with a pasangan (ꦔ꧀ ꦫ꧀ ꦲ꧀): KAJ T writes ꦩꦲ꧀ꦏꦺꦴꦠ, *mahkota*;
- the consonant after layar written twice (KAJ T ꦏꦂꦩ꧀ꦩ, *karma*);
- a root's last consonant written twice before a vowel-initial suffix (KAJ S ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀): where
  this project's rules find a root and suffix (`andhahan.from_rules`), whether the aksara
  double a consonant (or write wignyan, cecak, layar and then ha, nga, ra) there;
- wignyan, cecak, layar before the same letter between vowels (ꦲꦺꦴꦩꦃꦲꦺ, *omahé*): of the h, ng
  and r between vowels in PUJL, how many are written so;
- murda, mahaprana (ꦰ for s in *bakso* and Sanskrit words), dirgha (ꦷ ꦹ): the share of words
  with any;
- swara: of the words that start with a vowel, how many are written with a vowel letter (ꦄ ꦆ
  ꦈ ꦌ ꦎ) and not ha; and of the vowels after a vowel inside a word (KAJ ꦩꦄꦥ꦳꧀, *maaf*), how
  many with swara, and how many with ha rather than the ya or wa of the glide (*di-arani*
  ꦢꦶꦲꦫꦤꦶ, ꦢꦶꦪꦫꦤꦶ; KAJ *pi-ala* ꦥꦶꦲꦭ);
- pa cerek and nga lelet (ꦉ ꦊ) for re and le with pepet, and keret (ꦽ) for a cluster with re;
  older text writes ꦫꦼ, ꦭꦼ, ꦿꦼ;
- ai and au after a consonant with dirga mure (KAJ ꦱꦤ꧀ꦠꦻ, *santai*; ꦠꦻꦴꦭꦤ꧀, *taulan*) or as two
  vowels (ꦱꦤ꧀ꦠꦲꦶ);
- sy as sa with pengkal (KAJ ꦱꦾꦆꦂ, *syair*) or with rekan (ꦯ꦳);
- rekan (ꦏ꦳ ꦥ꦳ ꦗ꦳ …): of the f, v, z, kh, dz, sy, gh in PUJL, how many are written with cecak telu.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa.andhahan import from_rules  # noqa: E402
from transliterasi_jawa.lexicon import key  # noqa: E402

INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff"
C = "[ꦏ-ꦲ]"  # a consonant letter, murda and mahaprana too
PANGKON = "꧀"
MURDA_LETTERS = "ꦑꦓꦖꦘꦟꦡꦦꦨꦯꦬ"
MAHAPRANA_LETTERS = "ꦙꦜꦞꦣꦰ"
PLAIN_OF = dict(zip("ꦑꦓꦖꦘꦟꦡꦦꦨꦯꦬ"
                    "ꦙꦜꦞꦣꦰ",
                    "ꦏꦒꦕꦚꦤꦠꦥꦧꦱꦫ"
                    "ꦗꦛꦝꦝꦱ"))
SWARA = {"ꦄ": "ꦲ", "ꦆ": "ꦲꦶ", "ꦇ": "ꦲꦷ",
         "ꦈ": "ꦲꦸ", "ꦌ": "ꦲꦺ", "ꦎ": "ꦲꦺꦴ",
         "ꦍ": "ꦲꦻ", "ꦅ": "ꦲꦶ"}
FOLDED = {"ꦉ": "ꦫꦼ", "ꦊ": "ꦭꦼ", "ꦋ": "ꦭꦼꦴ",
          "ꦽ": "ꦿꦼ", "ꦷ": "ꦶ", "ꦹ": "ꦸ", "꦳": ""}
SIGEG = {"ꦔ": "ꦁ", "ꦫ": "ꦂ", "ꦲ": "ꦃ"}  # nga, ra, ha closing: the sign
PUNCTUATION = re.compile("[꧁-꧍꧞꧟.,;:!?\"'()\\-–—\\s]")
VOWEL = "aiueoéèêAIUEOÉÈÊ"


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def neutral(aksara: str) -> str:
    """Aksara with every convention above set aside, and invisibles and punctuation."""
    a = nfc("".join(c for c in aksara if c not in INVISIBLE))
    a = PUNCTUATION.sub("", a)
    a = "".join(PLAIN_OF.get(c, c) for c in a)
    # ai and au with dirga mure (KAJ ꦱꦤ꧀ꦠꦻ, ꦠꦻꦴꦭꦤ꧀); sy as sa and pengkal (KAJ ꦱꦾꦆꦂ) or with rekan
    a = re.sub("(?<!^)\ua9bb\ua9b4", "\ua9b2\ua9b8", a)
    a = re.sub("(?<!^)\ua9bb", "\ua9b2\ua9b6", a)
    a = a.replace("\ua9b1\ua9be", "\ua9b1")
    a = "".join(SWARA.get(c, FOLDED.get(c, c)) for c in a)
    a = re.sub(f"([ꦔꦫꦲ]){PANGKON}(?={C}|$)", lambda m: SIGEG[m[1]], a)
    a = re.sub("ꦁꦔ|ꦂꦫ|ꦃꦲ", lambda m: m[0][1], a)  # ꦃꦲ: ꦲ
    a = re.sub(f"({C}){PANGKON}\\1", r"\1", a)  # doubled consonants: one
    a = a.replace("\ua9aa\ua9be", "\ua9aa")  # ya and pengkal: doubled ya
    # ha for a glide between vowels (di-arani ꦢꦶꦲꦫꦤꦶ, ꦢꦶꦪꦫꦤꦶ)
    a = re.sub("(?<=[\ua9b6\ua9ba])(?<!\ua9ba\ua9b4)\ua9aa|(?<=[\ua9b8\ua9b4])\ua9ae", "\ua9b2", a)
    a = re.sub(f"ꦂ({C}){PANGKON}\\1", "ꦂ\\1", a)
    a = re.sub(f"ꦚ{PANGKON}(?=[ꦕꦗ])", f"ꦤ{PANGKON}", a)  # nc, nj with na
    a = re.sub(f"^ꦲ(?=ꦁ|[ꦤꦩꦔ]{PANGKON})", "", a)  # initial ha: none
    a = re.sub(f"^ꦁ", f"ꦔ{PANGKON}", a)
    return a


def count(aksara: str, pujl: str = "") -> Counter:
    """Which side of each convention one word's aksara take: for each convention, "<name>" is
    how often it takes the side named and "<name> of" how often it could have."""
    a = nfc("".join(c for c in aksara if c not in INVISIBLE))
    p = nfc(pujl)
    pl = p.lower()
    n: Counter = Counter()

    def tally(name: str, yes: int, of: int) -> None:
        if of:
            n[name] += yes
            n[name + " of"] += of

    base = "".join(PLAIN_OF.get(c, c) for c in a)
    tally("nc, nj with nya", len(re.findall(f"ꦚ{PANGKON}[ꦕꦗ]", base)),
          len(re.findall(f"[ꦚꦤ]{PANGKON}[ꦕꦗ]", base)))
    if re.match(r"(?:m[bp]|n[dtcj]|ng[gk])", pl):
        tally("initial nasal cluster with ha", bool(re.match(f"ꦲ(?:ꦁ|{C}{PANGKON})", base)), 1)
    for name, sign, letter in (("ng", "ꦁ", "ꦔ"), ("r", "ꦂ", "ꦫ"),
                               ("h", "ꦃ", "ꦲ")):
        signs = len(re.findall(f"{sign}(?={C})(?!{letter})", base))  # ꦃꦲ is the next convention
        pasangan = len(re.findall(f"(?<=.){letter}{PANGKON}(?={C})", base))
        tally(f"{name} closing before a consonant as {'cecak' if name == 'ng' else 'layar' if name == 'r' else 'wignyan'}",
              signs, signs + pasangan)
    after_layar = re.findall(f"ꦂ({C})({PANGKON}\\1)?", base)
    tally("consonant after layar doubled", sum(bool(d) for _, d in after_layar), len(after_layar))
    k = key(p)
    if len(k) >= 4 and not p[:1].isupper():
        ruled = from_rules(k)
        if ruled:
            doubled = re.search(f"({C}){PANGKON}\\1|ꦃꦲ|ꦁꦔ|ꦂꦫ", base)
            tally("root's consonant doubled before a suffix", bool(doubled), 1)
    # h (not of dh, th), ng and r between vowels in PUJL; written with the sign and the letter
    between = {"\ua983\ua9b2": r"(?<![dtgn])h", "\ua981\ua994": "ng", "\ua982\ua9ab": "r"}
    could = sum(len(re.findall(f"(?<=[{VOWEL}]){latin}(?=[{VOWEL}])", pl)) for latin in between.values())
    tally("sign before the same letter between vowels",
          min(could, sum(base.count(pair) for pair in between)), could)
    words = 1
    tally("murda", bool(set(a) & set(MURDA_LETTERS)), words)
    tally("mahaprana", bool(set(a) & set(MAHAPRANA_LETTERS)), words)
    tally("dirgha", bool(set(a) & {"ꦷ", "ꦹ"}), words)
    if pl[:1] and pl[0] in VOWEL.lower():
        tally("initial vowel as swara", a[:1] in SWARA, 1)
    inner = len(re.findall(f"(?<=[{VOWEL}])[{VOWEL}]", pl[1:]))
    tally("vowel after a vowel as swara", min(inner, sum(c in SWARA for c in a[1:])), inner)
    tally("vowel after a vowel with ha", min(inner, len(re.findall("[\ua9b6\ua9ba\ua9b8\ua9b4]\ua9b2", a))), inner)
    for name, letter, latin in (("pa cerek", "ꦉ", "r"), ("nga lelet", "ꦊ", "l")):
        could = len(re.findall(f"(?:^|(?<=[{VOWEL}ngkrh]))(?<!ng)(?<!ny){latin}e(?![́̀])", pl))
        tally(f"{name} for {latin}e", min(could, a.count(letter)), could)
    could = len(re.findall(f"(?<=[bcdfgjkmpstvw])re(?![́̀])", pl))
    tally("keret for Cre", min(could, a.count("ꦽ")), could)
    diphthongs = len(re.findall(f"(?<=[^{VOWEL}])a[iu]", pl))
    tally("ai, au with dirga mure", min(diphthongs, a.count("\ua9bb")), diphthongs)
    sy = pl.count("sy")
    tally("sy as sa with pengkal", min(sy, len(re.findall("[\ua9b1\ua9af]\ua9be", a))), sy)
    loans = len(re.findall("f|v|z|kh|dz|sy|gh", pl))
    tally("rekan", min(loans, a.count("꦳")), loans)
    return n
