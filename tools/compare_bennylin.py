"""transliterasi-jawa against Benny Lin's transliterator (bennylin.github.io/transliterasijawa).

    python tools/compare_bennylin.py --held <held-out file> [--cache DIR] [--json OUT]
    python tools/compare_bennylin.py --held <held-out file> --examples OUT [--sample N]

Benny Lin's scripts are fetched into the cache (default ~/.cache/transliterasi-jawa/bennylin) and
run unchanged under Node (tools/bennylin/harness.js); they are not part of this repository. Its
page's defaults are kept except where its own help says otherwise for this kind of text (mode
*kopas*: e is pepet and é, è taling, "for text from Javanese Wikipedia").

Aksara to Latin. Each sentence of data/eval (the review's and Wikipedia's) is written in aksara
three ways: KAJ Simplified (this project's transforms, with a root's last consonant twice before a
suffix), KAJ Traditional, and by Benny Lin's own Latin to aksara. Its writer puts U+200B between
words (with either of its spasi settings); they are taken out, as no page of aksara carries word
marks, and its reader would turn them back into spaces (`BennyLin.to_plain_aksara`; the same in
the round trip). Both read each back, and the output is compared with the sentence:

- letters, at four levels: *as written* (lower case, letters and their accents, with Benny
  Lin's markers _ and U+200B taken out), *pepet-neutral* (ê and ě read e, since PUJL writes pepet
  e), *accent-blind* (no accents at all), and *each e by its own standard* (`own_e`: PUJL's é
  and è and Benny Lin's e are taling, PUJL's e and Benny Lin's ê pepet; é against è is not
  counted, nor are other accents): the character error rate (edit distance / letters), the
  sentences that come back exactly, and the words that do. Every reading is judged against the
  sentence as written: a reader of KAJ Simplified aksara has to undo their doubled consonants;
- word boundaries, aligned through the letters: found and false, where a word is told by a space
  or punctuation, and, more generously, also by Benny Lin's _ and U+200B;
- taling: in sentences that write é or è, what each é and è comes back as, and each unaccented e
  (in those sentences, the writer's pepet);
- per sentence, which system has fewer errors at levels 2 to 4: wins, losses and
  ties, a two-sided sign test, and a bootstrap 95% interval for the difference in error rate.

Latin to aksara. Each word of the held-out pages (aksara_spellings.py --held) that the lexicon
knows a standard spelling for is given in that spelling, and the aksara each system writes is
compared with the aksara the pages wrote it in (weighted by how often), exactly and with murda,
mahaprana and swara read as the plain letter, U+200B, ZWNJ and ZWJ aside.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import random
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

from rapidfuzz.distance import Levenshtein

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
from benchmark_inputs import identify_held  # noqa: E402
from aksara_conventions import count as conventions, neutral  # noqa: E402
from evaluate import WORDS, doubled  # noqa: E402
from transliterasi_jawa import latin_to_aksara, transliterate  # noqa: E402
from transliterasi_jawa.lexicon import key  # noqa: E402
from transliterasi_jawa.taling import standard  # noqa: E402
from transliterasi_jawa.transforms import JGST_TO_AKSARA, run, to_aksara  # noqa: E402

SOURCES = {
    "trans.js": "https://jv.wikipedia.org/w/index.php?title=Panganggo:Bennylin/trans.js"
                "&action=raw&ctype=text/javascript",
    "transliterator-jawa.js": "https://bennylin.github.io/transliterasi/js/transliterator-jawa.js",
}
MARKERS = "_\u200b@#"  # Benny Lin's reader: _ a ha read as a vowel, U+200B a pangkon
INVISIBLE = "\u200b\u200c\u200d\ufeff"


# Benny Lin's transliterator ------------------------------------------------------------------

def fetch(cache: Path) -> dict[str, str]:
    """The scripts, fetched once into `cache`; their SHA-256, to say which version was run."""
    cache.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, url in SOURCES.items():
        path = cache / name
        if not path.exists():
            for attempt in range(5):
                req = urllib.request.Request(url, headers={"User-Agent": "transliteration-comparison"})
                try:
                    data = urllib.request.urlopen(req, timeout=60).read()
                    break
                except Exception:  # noqa: BLE001 (rate limits: wait and try again)
                    time.sleep(10 * (attempt + 1))
            else:
                raise SystemExit(f"could not fetch {url}")
            if not data.lstrip().startswith(b"/*"):
                raise SystemExit(f"{url} did not give a script")
            path.write_bytes(data)
        out[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


class BennyLin:
    def __init__(self, cache: Path):
        self.proc = subprocess.Popen(["node", str(ROOT / "tools/bennylin/harness.js"), str(cache)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                     encoding="utf-8")

    def call(self, **req) -> str:
        self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())["out"] or ""

    def to_aksara(self, text: str, mode: str = "kopas", spasi: str = "with") -> str:
        return self.call(dir="latin", text=text, mode=mode, spasi=spasi)

    def to_plain_aksara(self, text: str, mode: str = "kopas") -> str:
        """Its aksara as a page of aksara has them: without the U+200B its writer puts between
        words (with either spasi), which mark word boundaries no aksara text carries and which
        its reader turns back into spaces."""
        return "".join(c for c in self.to_aksara(text, mode) if c not in INVISIBLE)

    def to_latin(self, aksara: str) -> str:
        return self.call(dir="aksara", text=aksara)


def ketik_spelling(pujl: str) -> str:
    """PUJL in Benny Lin's ketik spelling: pepet e as ê, taling é and è as e."""
    text = unicodedata.normalize("NFD", pujl)
    text = re.sub("e(?![\u0301\u0300])", "e\u0302", text)
    text = re.sub("([eE])[\u0301\u0300]", r"\1", text)
    return unicodedata.normalize("NFC", text)


# Letters and boundaries ------------------------------------------------------------------------

TALING_MARKS, PEPET_MARKS = "\u0301\u0300", "\u0302\u030c\u0306"


def own_e(text: str, standard: str = "pujl") -> str:
    """The text with each e written as taling (ɛ) or pepet (ə), read by the writer's standard:
    PUJL writes taling é or è and pepet e; Benny Lin's Latin writes taling e and pepet ê (or ě).
    The two standards are then one: taling and pepet count, é against è does not."""
    plain_e = "ə" if standard == "pujl" else "ɛ"
    text, out, i = unicodedata.normalize("NFD", text), [], 0
    while i < len(text):
        c = text[i]
        if c in "eE":
            mark = text[i + 1] if i + 1 < len(text) else ""
            v = "ɛ" if mark and mark in TALING_MARKS else "ə" if mark and mark in PEPET_MARKS else plain_e
            out.append(v if c == "e" else v.upper())
            i += 2 if mark and mark in TALING_MARKS + PEPET_MARKS else 1
            continue
        out.append(c)
        i += 1
    return unicodedata.normalize("NFC", "".join(out))


def letters(text: str, level: int, standard: str = "pujl") -> str:
    """The text's letters, lower case: 1 as written, 2 with ê and ě read e, 3 with no accents,
    4 with each e read as taling or pepet by the writer's own standard (`own_e`) and no other
    accents."""
    if level == 4:
        text = own_e(text, standard)
    text = unicodedata.normalize("NFD", text.lower())
    out = []
    for c in text:
        if unicodedata.combining(c):
            if out and (level == 1 or (level == 2 and c not in "\u0302\u030c")):
                out[-1] += c
        elif c.isalpha() and c != "ˆ":
            out.append(c)
    return unicodedata.normalize("NFC", "".join(out))


def clean(text: str) -> str:
    """Benny Lin's markers out: _ (ha read as a vowel), U+200B (pangkon), @ and #."""
    return "".join(c for c in text if c not in MARKERS)


def bounds(text: str, generous: bool = False) -> tuple[str, set[int]]:
    """Accent-blind letters, and where a word starts: after a space or punctuation (not a hyphen
    or apostrophe inside a word), and if `generous` after Benny Lin's _ and U+200B too."""
    if not generous:
        text = clean(text)
    text = unicodedata.normalize("NFD", text.lower())
    out, starts, gap = "", set(), ""
    for c in text:
        if unicodedata.combining(c):
            continue
        if c.isalpha() and c != "ˆ":
            if out and gap and gap.strip("-'‘’ʿˆ") != "" or (out and gap and " " in gap):
                starts.add(len(out))
            out += c
            gap = ""
        else:
            gap += c
    return out, starts


def gold_bounds(sentence: str) -> tuple[str, set[int]]:
    out, starts = "", set()
    for word in WORDS.findall(sentence):
        w = letters(word, 3)
        if not w:
            continue
        if out:
            starts.add(len(out))
        out += w
    return out, starts


def aligned(gold: str, read: str, starts: set[int]) -> set[int]:
    """Word starts at letters of `read`, at the same letters of `gold`."""
    out = set()
    for op in Levenshtein.opcodes(gold, read):
        for p in starts:
            if op.dest_start <= p < op.dest_end or p == op.dest_end == len(read):
                out.add(op.src_start + (p - op.dest_start) if op.tag == "equal" else op.src_start)
    return out


def words_right(gold_words: list[str], read: str) -> int:
    """How many of the words come back exactly, aligned through the letters."""
    gold = "".join(gold_words)
    spans, a = [], 0
    for w in gold_words:
        spans.append((a, a + len(w)))
        a += len(w)
    bad = set()
    for op in Levenshtein.opcodes(gold, read):
        if op.tag == "equal":
            continue
        for n, (a, b) in enumerate(spans):
            if op.tag == "insert":
                if a < op.src_start <= b or (op.src_start == 0 and n == 0):
                    bad.add(n)
            elif op.src_start < b and op.src_end > a:
                bad.add(n)
    return len(gold_words) - len(bad)


def taling(gold: str, read: str) -> collections.Counter:
    """In a sentence that writes é or è: what each é, è and unaccented e comes back as."""
    g, r = letters(gold, 1), letters(read, 1)
    if not re.search("[éè]", g):
        return collections.Counter()
    out = collections.Counter()
    for op in Levenshtein.opcodes(letters(gold, 3), letters(read, 3)):
        if op.tag != "equal":
            continue
        for i in range(op.src_end - op.src_start):
            a, b = g[op.src_start + i], r[op.dest_start + i]
            if a in "éèe":
                out[(a, b if b in "éèeêě" else "other")] += 1
    return out


# Aksara to Latin ------------------------------------------------------------------------------

def to_latin_rows(sentences: list[str], benny: BennyLin) -> dict:
    sources = {
        "KAJ Simplified": lambda s: (to_aksara(doubled(s)), False),
        "KAJ Traditional": lambda s: (to_aksara(s, True), True),
        "Benny Lin": lambda s: (benny.to_plain_aksara(s), False),
    }
    result = {}
    for name, write in sources.items():
        per = {"ours": [], "benny": []}
        stats = {sys_: collections.Counter() for sys_ in per}
        for sentence in sentences:
            aksara, traditional = write(sentence)
            outs = {"ours": transliterate(aksara, traditional), "benny": benny.to_latin(aksara)}
            gold3, want = gold_bounds(sentence)
            gold_words = [letters(w, 3) for w in WORDS.findall(sentence) if letters(w, 3)]
            for sys_, out in outs.items():
                st = stats[sys_]
                row = {}
                own = "benny" if sys_ == "benny" else "pujl"
                for level in (1, 2, 3, 4):
                    g, r = letters(sentence, level), letters(clean(out), level, own)
                    d = Levenshtein.distance(g, r)
                    st[f"errors {level}"] += d
                    st[f"letters {level}"] += len(g)
                    st[f"exact {level}"] += d == 0
                    row[level] = (d, len(g))
                    if level in (2, 3, 4):
                        words = [letters(w, level) for w in WORDS.findall(sentence) if letters(w, level)]
                        st[f"words right {level}"] += words_right(words, r)
                        st[f"words {level}"] += len(words)
                st["sentences"] += 1
                for generous in (False, True):
                    read3, starts = bounds(out, generous)
                    got = aligned(gold3, read3, starts)
                    tag = " generous" if generous else ""
                    st["boundaries"] += 0 if generous else len(want)
                    st["found" + tag] += len(want & got)
                    st["false" + tag] += len(got - want)
                for (a, b), n in taling(sentence, clean(out)).items():
                    st[f"taling {a}>{b}"] += n
                st["markers"] += any(c in out for c in MARKERS)
                st["invisible"] += any(c in out for c in INVISIBLE)
                per[sys_].append(row)
        result[name] = {"stats": {k: dict(v) for k, v in stats.items()},
                        # per sentence: errors pepet-neutral, accent-blind, own e; letters (own e)
                        "per sentence": {sys_: [[r[2][0], r[3][0], r[4][0], r[4][1]] for r in rows]
                                         for sys_, rows in per.items()},
                        "paired": {f"level {lv}": paired([r[lv] for r in per["ours"]],
                                                         [r[lv] for r in per["benny"]])
                                   for lv in (2, 3, 4)}}
    return result


def paired(ours: list[tuple[int, int]], benny: list[tuple[int, int]], reps: int = 2000) -> dict:
    """Sentence by sentence: wins, losses, ties for ours (fewer errors), the sign test, and a
    bootstrap 95% interval for Benny Lin's error rate minus ours."""
    wins = sum(a[0] < b[0] for a, b in zip(ours, benny))
    losses = sum(a[0] > b[0] for a, b in zip(ours, benny))
    n = wins + losses
    k = min(wins, losses)
    if n:
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n) if n <= 1000 else \
            math.erfc(abs(wins - losses) / math.sqrt(n) / math.sqrt(2))
    else:
        p = 1.0
    rng = random.Random(0)
    m = len(ours)
    diffs = []
    for _ in range(reps):
        idx = [rng.randrange(m) for _ in range(m)]
        lo = sum(ours[i][1] for i in idx) or 1
        diffs.append((sum(benny[i][0] for i in idx) - sum(ours[i][0] for i in idx)) / lo)
    diffs.sort()
    total = sum(x[1] for x in ours) or 1
    return {"wins": wins, "losses": losses, "ties": m - n, "sign test p": p,
            "difference": (sum(x[0] for x in benny) - sum(x[0] for x in ours)) / total,
            "95% interval": [diffs[int(0.025 * reps)], diffs[int(0.975 * reps)]]}


# Latin to aksara ------------------------------------------------------------------------------

MURDA = dict(zip("ꦟꦯꦡꦣꦦꦨꦑꦓꦖꦙꦜꦞꦬꦰ", "ꦤꦱꦠꦢꦥꦧꦏꦒꦕꦗꦛꦝꦫꦱ"))
SWARA = {"ꦄ": "ꦲ", "ꦆ": "ꦲꦶ", "ꦇ": "ꦲꦷ", "ꦈ": "ꦲꦸ", "ꦌ": "ꦲꦺ", "ꦎ": "ꦲꦺꦴ", "ꦍ": "ꦲꦻ"}


def plain(aksara: str) -> str:
    """Aksara with murda, mahaprana and swara read as the plain letter, invisibles aside."""
    aksara = "".join(c for c in aksara if c not in INVISIBLE)
    aksara = "".join(MURDA.get(c, c) for c in aksara)
    return "".join(SWARA.get(c, c) for c in aksara)


NASAL_PALATAL = re.compile("\ua99a\ua9c0(?=[\ua995\ua997])")  # nya pangkon before ca, ja
INITIAL_HA = re.compile("^\ua9b2(?:\ua981|(?=[\ua9a4\ua9a9\ua99a\ua994]\ua9c0))")  # ha (+ cecak) before a nasal cluster


def conventions_aside(aksara: str) -> str:
    """`plain`, and KAJ's choices where older practice differs read as one: nc and nj with nya
    or na (KAJ p. 38 writes na), and a word-initial nasal before a stop with or without ha (KAJ
    p. 40 writes ha: ꦲꦤ꧀ꦢꦢꦶ, ꦲꦁꦒꦮ; older books ꦤ꧀ꦢꦢꦶ, ꦔ꧀ꦒꦮ)."""
    aksara = NASAL_PALATAL.sub("\ua9a4\ua9c0", plain(aksara))
    m = INITIAL_HA.match(aksara)
    if m:
        aksara = ("\ua994\ua9c0" if m.group() == "\ua9b2\ua981" else "") + aksara[m.end():]
    return aksara


def to_aksara_rows(held: Path, benny: BennyLin) -> dict:
    stats: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    seen: set[str] = set()
    examples: dict[str, list] = collections.defaultdict(list)
    spellings: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for line in held.read_text().splitlines():
        reading, jgst, count = line.split("\t")
        k = key(reading)
        if len(k) < 2:
            continue
        spellings[k][jgst] += int(count)
    systems = {
        "ours, Simplified": lambda w: latin_to_aksara(w),
        "ours, Traditional": lambda w: latin_to_aksara(w, True),
        "Benny Lin (kopas)": lambda w: benny.to_aksara(w, "kopas", "without"),
        "Benny Lin (ketik, its default)": lambda w: benny.to_aksara(ketik_spelling(w), "ketik", "without"),
    }
    used: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for k, found in spellings.items():
        word = standard(k)
        if not word or word in seen:
            continue
        seen.add(word)
        attested: collections.Counter = collections.Counter()
        for j, n in found.items():
            attested[unicodedata.normalize("NFC", run(JGST_TO_AKSARA, j))] += n
        total = sum(attested.values())
        top = max(attested, key=attested.get)
        neutral_of = collections.Counter()
        for a, n in attested.items():
            neutral_of[neutral(a)] += n
            for name, c in conventions(a, word).items():
                used["pages"][name] += c * n
        outs = {name: f(word) for name, f in systems.items()}
        for name, out in outs.items():
            out = unicodedata.normalize("NFC", "".join(c for c in out if c not in INVISIBLE))
            st = stats[name]
            st["words"] += 1
            st["tokens"] += total
            exact = attested.get(out, 0)
            st["tokens exact"] += exact
            st["words as most written"] += out == "".join(c for c in top if c not in INVISIBLE)
            loose = sum(n for a, n in attested.items() if plain(a) == plain(out))
            st["tokens plain"] += loose
            st["tokens conventions aside"] += sum(n for a, n in attested.items()
                                                  if conventions_aside(a) == conventions_aside(out))
            st["tokens neutral"] += neutral_of.get(neutral(out), 0)
            st["words neutral as most written"] += neutral(out) == max(neutral_of, key=neutral_of.get)
            st["neutral edits"] += Levenshtein.distance(neutral(out), neutral(top)) * total
            st["neutral letters"] += len(neutral(top)) * total
            for c_name, c in conventions(out, word).items():
                used[name][c_name] += c * total
            if not neutral_of.get(neutral(out)) and total >= 20 and len(examples[name + ", substance"]) < 40:
                examples[name + ", substance"].append((word, top, out))
            if not loose and len(examples[name]) < 12 and total >= 20:
                examples[name].append((word, top, out))
    return {"stats": {k: dict(v) for k, v in stats.items()}, "examples": dict(examples),
            "conventions": {k: dict(v) for k, v in used.items()}}


# Round trip -----------------------------------------------------------------------------------

EDITS = ("case", "space", "accent", "letter", "punctuation", "marker")


def edits(gold: str, out: str) -> collections.Counter:
    """The edits that turn `gold` into `out`, by kind: case (letters that differ only so), then,
    case aside, spaces, accents (e é è ê ě for one another), letters, punctuation and Benny Lin's
    markers (_, U+200B and other invisibles)."""
    n = collections.Counter()
    g, o = unicodedata.normalize("NFC", gold), unicodedata.normalize("NFC", out)
    for op in Levenshtein.opcodes(g.lower(), o.lower()):
        if op.tag == "equal":
            n["case"] += sum(a != b for a, b in zip(g[op.src_start:op.src_end], o[op.dest_start:op.dest_end]))
            continue
        a, b = g[op.src_start:op.src_end].lower(), o[op.dest_start:op.dest_end].lower()
        chars = a + b
        if chars and all(c in MARKERS or c in INVISIBLE for c in chars):
            n["marker"] += max(len(a), len(b))
        elif chars and all(c.isspace() or c in MARKERS or c in INVISIBLE for c in chars):
            n["space"] += max(len(a), len(b))
        elif op.tag == "replace" and len(a) == len(b) and all(x in "eéèêěɛə" and y in "eéèêěɛə" for x, y in zip(a, b)):
            n["accent"] += len(a)
            n["of which ê or ě for e"] += sum(x == "e" and y in "êě" for x, y in zip(a, b))
        elif chars and all(not c.isalnum() for c in chars):
            n["punctuation"] += max(len(a), len(b))
        else:
            n["letter"] += max(len(a), len(b))
    return n


def tidy(text: str) -> str:
    """Benny Lin's markers out (_, U+200B and other invisibles), spaces made single, none before
    punctuation or at either end: what any user would do to the output before using it."""
    text = "".join(c for c in text if c not in MARKERS and c not in INVISIBLE)
    text = re.sub(r"\s+", " ", text)
    return re.sub(r" (?=[.,;:!?)])", "", text).strip()


def round_trip_rows(sentences: list[str], benny: BennyLin) -> dict:
    """Each library's own Latin to aksara, then its own aksara to Latin, compared with the
    sentence; from the sentence as written and from it spelled the ways people write
    (evaluate_normalize: no accents, final -o, the pre-1972 spelling). From a respelling, the
    aksara are also compared with the aksara the same library writes from the sentence as
    written: each is judged by its own standard. Benny Lin's aksara go to its reader without the
    U+200B its writer puts between words: no aksara text carries word marks."""
    from evaluate_normalize import SPELLINGS, respell
    # from a respelling, each is compared with what it writes from the sentence as written in the
    # mode meant for it: Benny Lin's kopas (e pepet, é and è taling); ketik reads every e as taling
    proper_mode = {"Benny Lin, ketik": "Benny Lin, kopas"}
    systems = {
        "transliterasi-jawa, Simplified": (lambda t: latin_to_aksara(t), lambda a: transliterate(a)),
        "transliterasi-jawa, Traditional": (lambda t: latin_to_aksara(t, True), lambda a: transliterate(a, True)),
        "Benny Lin, kopas": (lambda t: benny.to_plain_aksara(t, "kopas"), benny.to_latin),
        "Benny Lin, ketik": (lambda t: benny.to_plain_aksara(t, "ketik"), benny.to_latin),
    }
    strip = lambda a: "".join(c for c in unicodedata.normalize("NFC", a) if c not in INVISIBLE)
    result = {}
    for spelling, how in SPELLINGS.items():
        inputs = [respell(x, how)[0] for x in sentences]
        result[spelling] = {}
        for name, (write, read) in systems.items():
            st, per = collections.Counter(), []
            for gold, given in zip(sentences, inputs):
                aksara = write(given)
                out = read(aksara)
                n = edits(gold, out)
                st.update(n)
                st["sentences"] += 1
                st["characters"] += len(gold)
                st["exact"] += out == gold
                st["exact, case aside"] += out.lower() == gold.lower()
                folded = sum(v for k, v in n.items() if k in EDITS and k != "case")
                # tidied on both sides, so that neither is judged on spacing the sentence itself has
                t, tg = tidy(out), tidy(gold)
                st["exact, tidied, case aside"] += t.lower() == tg.lower()
                nt = edits(tg, t)
                tidied = sum(v for k, v in nt.items() if k in EDITS and k != "case")
                st["edits, tidied, case aside"] += tidied
                # and each e as taling or pepet, by the library's own standard (Benny Lin's Latin
                # writes taling e and pepet ê; PUJL taling é, è and pepet e)
                ge, te = own_e(tg, "pujl"), own_e(t, "benny" if name.startswith("Benny") else "pujl")
                st["exact, tidied, case aside, own e"] += te.lower() == ge.lower()
                owned = sum(v for k, v in edits(ge, te).items() if k in EDITS and k != "case")
                st["edits, tidied, case aside, own e"] += owned
                per.append((folded, tidied, owned, len(gold)))
                for k in ("space", "accent", "letter", "punctuation"):
                    st[f"{k}, tidied"] += nt.get(k, 0)
                gw = [w.lower() for w in WORDS.findall(gold)]
                ow = [w.lower() for w in WORDS.findall(clean(out))]
                st["words"] += len(gw)
                st["words right"] += sum((collections.Counter(gw) & collections.Counter(ow)).values())
                if spelling != "as written":
                    proper = systems[proper_mode.get(name, name)][0](gold)
                    st["aksara as from the sentence as written"] += strip(aksara) == strip(proper)
                    st["aksara edits"] += Levenshtein.distance(strip(proper), strip(aksara))
                    st["aksara characters"] += len(strip(proper))
            result[spelling][name] = {"stats": dict(st), "per sentence": per}
    for spelling, rows in result.items():
        names = list(rows)
        rows_paired = {}
        for a in names[:2]:
            for b in names[2:]:
                # case aside and tidied, so that neither is judged on what any user would tidy
                rows_paired[f"{a} | {b}"] = paired([(t, n) for _, t, _, n in rows[a]["per sentence"]],
                                                   [(t, n) for _, t, _, n in rows[b]["per sentence"]])
                rows_paired[f"{a} | {b} | own e"] = paired([(e, n) for _, _, e, n in rows[a]["per sentence"]],
                                                            [(e, n) for _, _, e, n in rows[b]["per sentence"]])
        result[spelling]["paired"] = rows_paired
    return result


def report_round_trip(name: str, rows: dict) -> None:
    print(f"\n== {name}: round trip, Latin to aksara and back, each library by its own standard")
    for spelling, systems in rows.items():
        print(f"\n  from the sentence {'as written' if spelling == 'as written' else 'spelled: ' + spelling}")
        for sys_, r in systems.items():
            if sys_ == "paired":
                continue
            st = r["stats"]
            line = (f"    {sys_}: exact {pct(st.get('exact', 0), st['sentences'])}, case aside "
                    f"{pct(st.get('exact, case aside', 0), st['sentences'])}; words right "
                    f"{pct(st.get('words right', 0), st['words'])}; edits per 100 characters, case aside "
                    f"{100 * sum(st.get(k, 0) for k in EDITS if k != 'case') / st['characters']:.2f}: "
                    + ", ".join(f"{k} {st.get(k, 0)}" for k in EDITS)
                    + f" (of the accents, ê or ě for e {st.get('of which ê or ě for e', 0)})"
                    + f"; tidied: exact, case aside {pct(st.get('exact, tidied, case aside', 0), st['sentences'])}, "
                    f"edits per 100 characters {100 * st.get('edits, tidied, case aside', 0) / st['characters']:.2f}, "
                    f"each e by its own standard {100 * st.get('edits, tidied, case aside, own e', 0) / st['characters']:.2f} ("
                    + ", ".join(f"{k} {st.get(k + ', tidied', 0)}" for k in ("space", "accent", "letter", "punctuation"))
                    + ")")
            if "aksara characters" in st:
                line += (f"; aksara as from the sentence as written "
                         f"{pct(st.get('aksara as from the sentence as written', 0), st['sentences'])}, "
                         f"aksara edits {pct(st.get('aksara edits', 0), st['aksara characters'])}")
            print(line)
        for pair, p in systems["paired"].items():
            a, b, *e = pair.split(" | ")
            print(f"    paired, case aside, tidied{', each e by its own standard' if e else ''}: {a} fewer edits in {p['wins']}, {b} in {p['losses']}, tied "
                  f"{p['ties']}; p = {p['sign test p']:.2g}; {b} minus {a} {100 * p['difference']:.2f} "
                  f"per 100 characters (95% {100 * p['95% interval'][0]:.2f} to {100 * p['95% interval'][1]:.2f})")


# Examples -------------------------------------------------------------------------------------

def marked(gold: str, read: str, standard: str = "pujl") -> list:
    """The reading as runs of [text, how]: 0 right, 1 a letter the alignment with the sentence
    (each e by its writer's standard, other accents and markers aside) does not match, 2 the
    sentence's letters missing at that point (the text is those letters). Spaces and punctuation
    are never marked."""
    def index(text, own):
        flat, at = "", []
        for i, c in enumerate(text):
            for x in letters(clean(c), 4, own):
                flat += x
                at.append(i)
        return flat, at
    (g, _), (r, rat) = index(gold, "pujl"), index(read, standard)
    bad, missing = set(), collections.defaultdict(str)
    for op in Levenshtein.opcodes(g, r):
        if op.tag in ("replace", "insert"):
            bad.update(rat[op.dest_start:op.dest_end])
        elif op.tag == "delete":
            where = rat[op.dest_start] if op.dest_start < len(rat) else (rat[-1] + 1 if rat else 0)
            missing[where] += g[op.src_start:op.src_end]
    out = []
    for i in range(len(read) + 1):
        if i in missing:
            out.append([missing[i], 2])
        if i == len(read):
            break
        how = int(i in bad)
        if out and out[-1][1] == how:
            out[-1][0] += read[i]
        else:
            out.append([read[i], how])
    return out


def diff_runs(gold: str, out: str) -> list:
    """`out` as runs of [text, how], against `gold` with case aside: 0 the same, 1 changed or
    added (spaces, punctuation and markers too), 2 the text of `gold` missing at that point."""
    g, o = gold.lower(), out.lower()
    bad, missing = set(), {}
    for op in Levenshtein.opcodes(g, o):
        if op.tag in ("replace", "insert"):
            bad.update(range(op.dest_start, op.dest_end))
        elif op.tag == "delete":
            missing[op.dest_start] = missing.get(op.dest_start, "") + gold[op.src_start:op.src_end]
    runs = []
    for i in range(len(out) + 1):
        if i in missing:
            runs.append([missing[i], 2])
        if i == len(out):
            break
        how = int(i in bad)
        if runs and runs[-1][1] == how:
            runs[-1][0] += out[i]
        else:
            runs.append([out[i], how])
    return runs


def examples(sentences: list[str], held: Path, benny: BennyLin, n: int, seed: int = 0) -> dict:
    """A random sample (seeded) of sentences under 140 characters, each written in aksara the
    three ways and read back by both, and of held-out words seen at least 20 times, each
    written by both."""
    rng = random.Random(seed)
    sample = rng.sample([s for s in sentences if len(s) < 140], n)
    sources = {
        "KAJ Simplified": lambda s: (to_aksara(doubled(s)), False),
        "KAJ Traditional": lambda s: (to_aksara(s, True), True),
        "Benny Lin": lambda s: (benny.to_plain_aksara(s), False),
    }
    latin = []
    for number, sentence in enumerate(sample, 1):
        for name, write in sources.items():
            aksara, traditional = write(sentence)
            row = {"sentence": number, "aksara written as": name, "aksara": aksara, "gold": sentence}
            # each e by its own standard (Benny Lin's Latin: taling e, pepet ê)
            for sys_, out, own in (("ours", transliterate(aksara, traditional), "pujl"),
                                   ("benny", benny.to_latin(aksara), "benny")):
                g, r = letters(sentence, 4), letters(clean(out), 4, own)
                row[sys_] = out
                row[sys_ + " runs"] = marked(sentence, out, own)
                row[sys_ + " errors"] = Levenshtein.distance(g, r)
                row[sys_ + " letters"] = len(g)
            latin.append(row)

    spellings: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for line in held.read_text().splitlines():
        reading, jgst, count = line.split("\t")
        k = key(reading)
        if len(k) >= 2:
            spellings[k][jgst] += int(count)
    words, seen = [], set()
    for k, found in spellings.items():
        word = standard(k)
        if word and word not in seen and sum(found.values()) >= 20:
            seen.add(word)
            words.append((word, found))
    words.sort(key=lambda w: w[0])
    aksara = []
    for word, found in rng.sample(words, n):
        attested = collections.Counter()
        for j, c in found.items():
            attested[unicodedata.normalize("NFC", run(JGST_TO_AKSARA, j))] += c
        total = sum(attested.values())
        row = {"word": word, "tokens": total,
               "pages": [[a, c] for a, c in attested.most_common(3)]}
        for name, out in (("ours, Simplified", latin_to_aksara(word)),
                          ("ours, Traditional", latin_to_aksara(word, True)),
                          ("Benny Lin (kopas)", benny.to_aksara(word, "kopas", "without")),
                          ("Benny Lin (ketik, its default)", benny.to_aksara(word, "ketik", "without"))):
            out = unicodedata.normalize("NFC", "".join(c for c in out if c not in INVISIBLE))
            row[name] = out
            row[name + " share"] = attested.get(out, 0) / total
            row[name + " share, conventions aside"] = sum(
                c for a, c in attested.items() if conventions_aside(a) == conventions_aside(out)) / total
        aksara.append(row)
    trips = []
    for number, sentence in enumerate(sample, 1):
        for name, write, read in (
                ("transliterasi-jawa, Simplified", lambda t: latin_to_aksara(t), lambda a: transliterate(a)),
                ("transliterasi-jawa, Traditional", lambda t: latin_to_aksara(t, True), lambda a: transliterate(a, True)),
                ("Benny Lin, kopas", lambda t: benny.to_plain_aksara(t, "kopas"), benny.to_latin),
                ("Benny Lin, ketik", lambda t: benny.to_plain_aksara(t, "ketik"), benny.to_latin)):
            ak = write(sentence)
            out = read(ak)
            trips.append({"sentence": number, "system": name, "gold": sentence, "aksara": ak, "back": out,
                          "runs": diff_runs(sentence, out),
                          "edits": sum(v for k, v in edits(sentence, out).items() if k in EDITS and k != "case"),
                          "edits tidied": sum(v for k, v in edits(tidy(sentence), tidy(out)).items()
                                              if k in EDITS and k != "case"),
                          "edits tidied, own e": sum(
                              v for k, v in edits(own_e(tidy(sentence)), own_e(
                                  tidy(out), "benny" if name.startswith("Benny") else "pujl")).items()
                              if k in EDITS and k != "case"),
                          "characters": len(sentence)})
    return {"to latin": latin, "to aksara": aksara, "round trip": trips}


def escaped(text: str) -> str:
    """JSON with invisible characters written as \\u escapes."""
    return re.sub("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]",
                  lambda m: f"\\u{ord(m.group()):04x}", text)


# Report ---------------------------------------------------------------------------------------

def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.1f}%" if b else "–"


def report(name: str, rows: dict) -> None:
    print(f"\n== {name}: aksara to Latin")
    for source, r in rows.items():
        print(f"\n  aksara written as {source}")
        for sys_, st in r["stats"].items():
            label = "transliterasi-jawa" if sys_ == "ours" else "Benny Lin"
            print(f"    {label}: {st['sentences']} sentences")
            print("      error rate: as written {}, pepet-neutral {}, accent-blind {}, each e by its own "
                  "standard {}".format(
                      pct(st.get("errors 1", 0), st.get("letters 1")), pct(st.get("errors 2", 0), st.get("letters 2")),
                      pct(st.get("errors 3", 0), st.get("letters 3")), pct(st.get("errors 4", 0), st.get("letters 4"))))
            print("      sentences exact: as written {}, pepet-neutral {}, accent-blind {}".format(
                st.get("exact 1", 0), st.get("exact 2", 0), st.get("exact 3", 0)))
            print("      words right: pepet-neutral {}, accent-blind {}, each e by its own standard {}".format(
                pct(st.get("words right 2", 0), st.get("words 2")), pct(st.get("words right 3", 0), st.get("words 3")),
                pct(st.get("words right 4", 0), st.get("words 4"))))
            print("      boundaries: {} found ({}), {} false; counting _ and U+200B: {} ({}), {} false".format(
                st.get("found", 0), pct(st.get("found", 0), st["boundaries"]), st.get("false", 0),
                st.get("found generous", 0), pct(st.get("found generous", 0), st["boundaries"]),
                st.get("false generous", 0)))
            tal = {k[7:]: v for k, v in st.items() if k.startswith("taling ")}
            for g in "éèe":
                row = {k[2:]: v for k, v in tal.items() if k[0] == g}
                if row:
                    print(f"      {g} (gold) read: " + ", ".join(f"{k} {v}" for k, v in
                                                            sorted(row.items(), key=lambda x: -x[1])))
            print(f"      sentences with markers (_ U+200B @ #): {st.get('markers', 0)}; "
                  f"with invisible characters: {st.get('invisible', 0)}")
        for lv, p in r["paired"].items():
            what = {"level 2": "pepet-neutral", "level 3": "accent-blind", "level 4": "each e by its own standard"}[lv]
            print(f"    paired, {what}: ours fewer errors "
                  f"in {p['wins']}, Benny Lin in {p['losses']}, tied {p['ties']}; sign test p = "
                  f"{p['sign test p']:.2g}; Benny Lin's error rate minus ours {100 * p['difference']:.1f} "
                  f"points (95% {100 * p['95% interval'][0]:.1f} to {100 * p['95% interval'][1]:.1f})")


def report_to_aksara(held: Path, benny: BennyLin) -> dict:
    print("\n== Latin to aksara: words of held-out pages, in their standard spelling")
    identity = identify_held(held)
    print(f"  Input {identity['sample']} ({identity['records']} rows, SHA-256 {identity['sha256']})")
    ak = to_aksara_rows(held, benny)
    ak["input"] = identity
    for name, st in ak["stats"].items():
        print(f"  {name}: {st['words']} words, {st['tokens']} tokens: as the pages write them "
              f"{pct(st['tokens exact'], st['tokens'])}; as the most common spelling "
              f"{pct(st['words as most written'], st['words'])} of words; with murda, mahaprana "
              f"and swara aside {pct(st['tokens plain'], st['tokens'])}; and KAJ's nc, nj and "
              f"initial nasal aside {pct(st['tokens conventions aside'], st['tokens'])}; with every "
              f"convention aside {pct(st['tokens neutral'], st['tokens'])} (as the most common "
              f"spelling {pct(st['words neutral as most written'], st['words'])} of words; CER "
              f"{pct(st['neutral edits'], st['neutral letters'])})")
        for word, top, given in ak["examples"].get(name + ", substance", [])[:10]:
            print(f"      {word}: pages {top}, given {given}")
    print("\n  Conventions (% of the times each could be used, weighted by tokens):")
    names = list(ak["conventions"])
    print("  " + " " * 52 + "".join(f"{n[:14]:>16}" for n in names))
    for c in sorted({k for v in ak["conventions"].values() for k in v if not k.endswith(" of")}):
        cells = []
        for n in names:
            v = ak["conventions"][n]
            cells.append(f"{100 * v.get(c, 0) / v[c + ' of']:15.1f}%" if v.get(c + " of") else f"{'-':>16}")
        print(f"  {c:<52}" + "".join(cells))
    return ak


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--held", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache/transliterasi-jawa/bennylin")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--limit", type=int, default=0, help="at most N sentences per file")
    ap.add_argument("--examples", type=Path,
                    help="write a sample of sentences and words, with what each system gives, "
                         "to this JSON file, and measure nothing")
    ap.add_argument("--sample", type=int, default=24, help="with --examples: how many of each")
    ap.add_argument("--to-aksara-only", action="store_true",
                    help="measure only Latin to aksara, on the held-out words")
    ap.add_argument("--round-trip-only", action="store_true",
                    help="measure only the round trip (Latin to aksara and back)")
    args = ap.parse_args()
    versions = fetch(args.cache)
    benny = BennyLin(args.cache)
    if args.examples:
        sentences = [l for l in (ROOT / "data/eval/wikipedia.txt").read_text().splitlines() if l.strip()]
        out = {"bennylin sha256": versions, "input": identify_held(args.held),
               **examples(sentences, args.held, benny, args.sample)}
        args.examples.write_text(escaped(json.dumps(out, ensure_ascii=False, indent=1)))
        return
    out = {"bennylin sha256": versions, "round trip": {}, "to latin": {}}
    if args.to_aksara_only:
        out["to aksara"] = report_to_aksara(args.held, benny)
        if args.json:
            args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for path in (ROOT / "data/eval/review.txt", ROOT / "data/eval/wikipedia.txt"):
        sentences = [l for l in path.read_text().splitlines() if l.strip()]
        if args.limit:
            sentences = sentences[: args.limit]
        rows = round_trip_rows(sentences, benny)
        out["round trip"][path.name] = {s: {k: (v if k == "paired" else {"stats": v["stats"],
                                                 "per sentence": v["per sentence"]})
                                            for k, v in r.items()} for s, r in rows.items()}
        report_round_trip(path.name, rows)
    if args.round_trip_only:
        if args.json:
            args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for path in (ROOT / "data/eval/review.txt", ROOT / "data/eval/wikipedia.txt"):
        sentences = [l for l in path.read_text().splitlines() if l.strip()]
        if args.limit:
            sentences = sentences[: args.limit]
        rows = to_latin_rows(sentences, benny)
        out["to latin"][path.name] = rows
        report(path.name, rows)
    out["to aksara"] = report_to_aksara(args.held, benny)
    print(f"\nBenny Lin's scripts (SHA-256): {versions}")
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
