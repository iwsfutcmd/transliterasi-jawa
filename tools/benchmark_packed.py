"""Compare SQLite with the experimental portable dictionary in isolated workers."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from functools import lru_cache, partial
from pathlib import Path
from statistics import median
from time import perf_counter

from packed_dictionary import Packed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class Lookups:
    """Only the point-lookup operations used by the conversion pipeline."""

    def __init__(self, get):
        self.lookup = get

    def get(self, key, default=None):
        value = self.lookup(key)
        return default if value is None else value

    def __getitem__(self, key):
        value = self.lookup(key)
        if value is None:
            raise KeyError(key)
        return value

    def __contains__(self, key):
        return self.lookup(key) is not None


def install(data):
    """Run with the packed tables alone in a disposable worker."""
    from types import SimpleNamespace
    from transliterasi_jawa import aksara_segment
    from transliterasi_jawa.lexicon import Entry, Lexicon
    from transliterasi_jawa.normalize import Spellings

    packed = Packed(data, aksara_segment.checksum())

    @lru_cache(maxsize=8192)
    def frequency(key):
        row = packed.frequency(key)
        return Entry(*row) if row is not None else None

    @lru_cache(maxsize=8192)
    def forms(key):
        row = packed.forms(key)
        if row is None:
            return None
        total, counts, rw, _ = row
        return Spellings(counts, total, rw)

    lexicon = Lexicon(Lookups(frequency), total=packed.total)
    lexicon.hyphenated = packed.hyphenated
    lexicon.hyphens = packed.hyphens
    words = {s: Lookups(partial(packed.word, system=s)) for s in ("S", "T")}
    db = SimpleNamespace(words=words, forms=Lookups(forms), readings=packed.readings,
                         lexicon=lambda: lexicon)
    aksara_segment.database = lambda: db


def worker(args):
    from benchmark_dictionary import peak_mib
    lines = [] if args.fixtures else json.load(sys.stdin)
    first = perf_counter()
    from transliterasi_jawa import lexicon, normalize, segment, transliterate

    if args.worker == "packed":
        install(args.data.read_bytes())
    if args.worker in ("rust", "mmap"):
        from transliterasi_jawa.experimental import PackedNormalizer, PackedSegmenter

        mapped = args.worker == "mmap"
        convert = (PackedSegmenter(args.data, traditional=args.traditional, mmap=mapped)
                   if args.segment else PackedNormalizer(args.data, mmap=mapped))
    else:
        if lexicon.compiled() is None:
            raise RuntimeError("Build the stock SQLite dictionary first")
        convert = normalize if args.normalize else partial(
            segment if args.segment else transliterate, traditional=args.traditional)
    if args.fixtures:
        import transliterasi_jawa as jawa

        cases = json.loads(args.fixtures.read_text(encoding="utf-8"))
        for case in cases:
            result = getattr(jawa, case["operation"])(case["input"], **case["settings"])
            if result != case["expected"]:
                raise ValueError(case["id"])
            if case["inverse"]:
                inverse = getattr(jawa, case["inverse"])
                if inverse(result, **case["settings"]) != case["input"]:
                    raise ValueError(case["id"])
        print(f'{args.worker} passed {len(cases)} cases')
        return
    convert(lines[0])
    cold = perf_counter() - first
    start = perf_counter()
    results = list(map(convert, lines))
    elapsed = perf_counter() - start
    peak = peak_mib() if sys.platform in ("linux", "darwin") else None
    print(json.dumps([cold, elapsed, peak, hashlib.sha256(json.dumps(results).encode()).hexdigest()]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--fixtures", type=Path)
    operation = parser.add_mutually_exclusive_group()
    parser.add_argument("--traditional", action="store_true")
    operation.add_argument("--segment", action="store_true", help="segment Latin text")
    parser.add_argument("--unspaced", action="store_true", help="remove whitespace before segmentation")
    operation.add_argument("--normalize", action="store_true")
    parser.add_argument("--corpus", choices=("review", "wikipedia"), default="review")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--worker", choices=("packed", "sqlite", "rust", "mmap"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.traditional and args.normalize:
        parser.error("--traditional does not apply to normalization")
    if args.unspaced and not args.segment:
        parser.error("--unspaced requires --segment")
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    if args.worker:
        return worker(args)

    from transliterasi_jawa import to_aksara
    command = [sys.executable, __file__, str(args.data)]
    timings = {"sqlite": [], "packed": []}
    if args.fixtures:
        for mode in timings:
            subprocess.run(command + ["--worker", mode, "--fixtures", str(args.fixtures)], check=True)
        return
    if args.traditional:
        command.append("--traditional")
    if args.normalize or args.segment:
        timings["rust"] = []
        timings["mmap"] = []
        command.append("--normalize" if args.normalize else "--segment")
    corpus = ROOT / "data" / "eval" / f"{args.corpus}.txt"
    lines = corpus.read_text(encoding="utf-8").splitlines()
    if args.unspaced:
        lines = [re.sub(r"\s+", "", line) for line in lines]
    if not (args.normalize or args.segment):
        lines = [to_aksara(line, args.traditional) for line in lines]
    inputs = json.dumps(lines).encode()
    digests = set()
    for n in range(args.repeat):
        for mode in reversed(timings) if n % 2 else timings:
            raw = subprocess.check_output(command + ["--worker", mode], input=inputs)
            cold, elapsed, peak, digest = json.loads(raw)
            digests.add(digest)
            if len(digests) != 1:
                raise ValueError("dictionary output mismatch")
            timings[mode].append((cold, elapsed, peak))
            print(f"{mode} {elapsed:.3f} s", flush=True)
    for mode, times in timings.items():
        cold, elapsed, peak = zip(*times)
        memory = f", peak {median(peak):.1f} MiB" if peak[0] is not None else ""
        print(f"{mode} median {median(elapsed):.3f} s, first {median(cold)*1000:.1f} ms{memory}")
    print("SHA-256", digests.pop())


if __name__ == "__main__":
    main()
