"""Word counts from the Javanese web corpora of the Leipzig Corpora Collection.

    python tools/count_leipzig.py --out katantra/words/jv/leipzig.tsv [--held ~/leipzig-held.txt] \\
        jav-id_web_2013_30K jav-id_web_2015_30K

Corpora: https://wortschatz.uni-leipzig.de/en/download/Javanese (each a .tar.gz of one folder;
give the unpacked folders). They are under CC BY, and `katantra/words/jv/leipzig.tsv` is shared under it too.

These corpora are crawled from Indonesian websites, and half their sentences are Indonesian,
English or too short to tell. A sentence is counted only if it passes
`tools/orthography.py`'s strict check: Javanese function words, no Indonesian ones, no final -o
(*opo* for *apa*) and no pre-1972 spelling (*djawa*). A website whose sentences, taken together,
write final -o or the old spelling is left out whole. Soft hyphens (U+00AD), which the magazines
put inside words, are dropped. A sentence that is also in `data/eval/` is left out, so the
measurement stays on unseen text, and one in 16 (by the MD5 of its text) is held out: not
counted, but written to `--held` if it has 5 to 25 words and no digits, so that
`tools/evaluate.py` can measure the segmenter on web text it has not seen (most of it from the
magazine Panjebar Semangat). The held-out sentences are not kept in this repository. The Leipzig Wikipedia corpora are not used: they repeat the
Wikimedia dumps, held-out articles included.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

import icu

sys.path.insert(0, str(Path(__file__).resolve().parent))
from count_wikimedia import LATIN, MIN_COUNT, WORD  # noqa: E402
from orthography import Profile  # noqa: E402

EVAL = Path(__file__).resolve().parents[1] / "data" / "eval"


def clean(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\u00ad", ""))


def same(text: str) -> str:
    """A sentence as compared with the evaluation sets."""
    return " ".join(re.findall(r"\w+", text.lower()))


def sentences(folder: Path):
    """(site, sentence) for every sentence of a Leipzig corpus folder."""
    name = folder.name
    sites = {}
    for line in (folder / f"{name}-sources.txt").read_text().splitlines():
        sid, url, *_ = line.split("\t")
        sites[sid] = urlsplit(url).hostname or url
    site_of = {}
    for line in (folder / f"{name}-inv_so.txt").read_text().splitlines():
        sid, sentence = line.split("\t")
        site_of[sentence] = sites.get(sid, "")
    for line in (folder / f"{name}-sentences.txt").read_text().splitlines():
        sentence, _, text = line.partition("\t")
        yield site_of.get(sentence, ""), clean(text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpora", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--held", type=Path)
    args = ap.parse_args()
    evaluation = {same(line) for f in EVAL.glob("*.txt") for line in f.read_text().splitlines()}
    kept: list[tuple[str, str]] = []
    sites: dict[str, Profile] = collections.defaultdict(Profile)
    why: collections.Counter[str] = collections.Counter()
    for corpus in args.corpora:
        for site, text in sentences(corpus):
            profile = Profile.of(text)
            sites[site] += profile
            verdict = profile.verdict(strict=True)
            if verdict is None and same(text) in evaluation:
                verdict = "in evaluation set"
            if verdict:
                why[verdict] += 1
            else:
                kept.append((site, text))
    bad_sites = {s for s, p in sites.items() if p.spelling()}
    total: collections.Counter[str] = collections.Counter()
    held = []
    for site, text in kept:
        if site in bad_sites:
            why["site: " + sites[site].spelling()] += 1
            continue
        if hashlib.md5(text.encode()).hexdigest()[0] == "0":
            why["held out"] += 1
            if 5 <= len(text.split()) <= 25 and not re.search(r"\d", text):
                held.append(text)
            continue
        why["counted"] += 1
        for match in WORD.finditer(text):
            word = match.group().replace("\u2019", "'").replace("\u02bc", "'").lower()
            if LATIN.containsAll(word):
                total[word] += 1
    print(f"sentences: {dict(why.most_common())}; sites left out: {sorted(bad_sites)}",
          file=sys.stderr)
    if args.held:
        args.held.write_text("".join(t + "\n" for t in held))
    collator = icu.Collator.createInstance(icu.Locale("jv"))
    rows = sorted((w for w, n in total.items() if n >= MIN_COUNT), key=collator.getSortKey)
    with args.out.open("w") as out:
        for word in rows:
            out.write(f"{word}\t{total[word]}\n")


if __name__ == "__main__":
    main()
