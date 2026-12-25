"""Exercise Unicode, analysis offsets and arbitrary stream cuts with reproducible seeds."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from transliterasi_jawa import Transliterator  # noqa: E402

TOKENS = (
    "ꦲꦏꦸ", "ꦲꦤ", "ꦏ꧀", "ꦲꦶ", "꦳", "ꦺ", "꧀", "ꦤ", "ꦼ", "ꧏ", "꧋", "ꦄ", "ꦂ",
    "aku", "dheweke", "é", "e\u0300", "A", "ng", "o", "-", " ", " ", "7", "!", "😀", "中",
    "\u0301", "\u0323", "\u0344", "\u00ad", "\u200b", "\u200c", "\u200d", "\u2060",
    "\t", "\r", "\n", "\r\n",
)


# ICU4X 0.7 and ICU4C 78.2 disagree on [:L:] for these unassigned
# scalars. Limit CI exceptions to the observed seed and scalar together.
KNOWN = {342: 0x3E573, 972: 0x3DFCA, 2378: 0x3D8E6, 2563: 0x3FA71, 2624: 0x3D8A1}


def sample(seed: int) -> tuple[str, list[str], Transliterator, bool]:
    rng = random.Random(seed)
    # Mix likely clusters, incomplete Javanese syllables and arbitrary
    # Unicode scalars. Surrogates are outside the UTF-8 input domain.
    scalar = rng.randrange(0x110000 - 0x800)
    other = chr(scalar if scalar < 0xD800 else scalar + 0x800)
    tokens = TOKENS + (other, chr(rng.randrange(0xA980, 0xA9E0)), "\0")
    text = "".join(rng.choices(tokens, k=rng.randrange(25)))
    cuts = sorted([0, len(text)] + [rng.randrange(len(text) + 1) for _ in range(8)])
    chunks = [text[i:j] for i, j in zip(cuts, cuts[1:])]
    engine = Transliterator(orthography=rng.choice(("simplified", "traditional")),
                            normalize=rng.choice((False, True)), segment=rng.choice((False, True)))
    return text, chunks, engine, rng.choice((False, True))


def check(seed: int, *, substitute: str = "") -> list:
    text, chunks, engine, paragraphs = sample(seed)
    if substitute:
        text = text.replace(substitute, "\ufffd")
        chunks = [s.replace(substitute, "\ufffd") for s in chunks]
    records = re.split(r"(\r\n|\r|\n)", text)
    outputs = []
    for target, convert, analyze in (
        (None, engine.normalize_latin, engine.analyze_latin),
        ("aksara", engine.to_aksara, engine.analyze_writing),
        ("latin", engine.to_latin, engine.analyze_aksara),
        ("jgst", engine.to_jgst, engine.analyze_jgst),
    ):
        options = {"paragraphs": paragraphs} if target == "aksara" else {}
        result = analyze(text, **options)
        assert result.source == text and result.text == convert(text, **options)
        source = output = 0
        for span in result.spans:
            assert source == span.source_start <= span.source_end
            assert output == span.output_start <= span.output_end
            source, output = span.source_end, span.output_end
        assert (source, output) == (len(text), len(result.text))
        for unit, encoding, size in (("utf-8", "utf-8", 1), ("utf-16", "utf-16-le", 2)):
            for span, encoded in zip(result.spans, result.ranges(unit), strict=True):
                for name in ("source_start", "source_end", "output_start", "output_end"):
                    value = text if name.startswith("source") else result.text
                    assert getattr(encoded, name) * size == len(value[:getattr(span, name)].encode(encoding))
        outputs.append(result.text)
        if target:
            expected = [convert(line, **options) + end for line, end in zip(records[::2], records[1::2])]
            if records[-1]:
                expected.append(convert(records[-1], **options))
            assert list(engine.stream(chunks, target=target, **options)) == expected
            outputs.append(expected)
    return outputs


def run_backend(mode: str, seed: int, cases: int) -> list[bytes]:
    command = [sys.executable, __file__, "--seed", str(seed), "--cases", str(cases)]
    env = dict(os.environ, TRANSLITERASI_JAWA_ICU4X=mode)
    return subprocess.check_output(command, env=env, timeout=300).splitlines()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cases", type=int, default=100)
    ap.add_argument("--compare", action="store_true", help="check stock ICU4X against PyICU")
    ap.add_argument("--report-known", action="store_true",
                    help="warn for documented unassigned-scalar differences during comparison")
    args = ap.parse_args()
    if args.cases < 1:
        ap.error("--cases must be positive")
    if args.compare:
        stock = run_backend("1", args.seed, args.cases)
        pyicu = run_backend("0", args.seed, args.cases)
        known = 0
        for seed, (a, b) in enumerate(zip(stock, pyicu, strict=True), args.seed):
            if a == b:
                continue
            if args.report_known and seed in KNOWN:
                scalar = chr(KNOWN[seed])
                if (unicodedata.category(scalar) == "Cn" and scalar in sample(seed)[0]
                        and json.loads(a)["substituted"] == json.loads(b)["substituted"]):
                    print(f"Known difference at seed {seed} with U+{ord(scalar):04X}", file=sys.stderr)
                    known += 1
                    continue
            raise SystemExit(f"Backend mismatch at seed {seed}: {sample(seed)[0]!a}")
        print(f"Compared {args.cases} cases starting at seed {args.seed}, {known} known differences")
        return
    for seed in range(args.seed, args.seed + args.cases):
        try:
            row = {"outputs": check(seed)}
            if seed in KNOWN:
                row["substituted"] = check(seed, substitute=chr(KNOWN[seed]))
            print(json.dumps(row))
        except Exception as exc:
            raise AssertionError(f"Seed {seed}: {sample(seed)[0]!a}") from exc


if __name__ == "__main__":
    main()
