"""Compare SQLite with the experimental two-table substitution in isolated workers."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from functools import lru_cache, partial
from pathlib import Path
from statistics import median
from time import perf_counter

from packed_dictionary import Packed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def install(data, db, entries):
    """Only replace point lookups in this disposable worker. Keep the same LRU size."""
    from transliterasi_jawa.aksara_segment import checksum
    from transliterasi_jawa.lexicon import Entry

    packed = Packed(data, checksum())

    def get(system, key, default=None):
        result = packed.word(key, system)
        return default if result is None else result

    for system, words in db.words.items():
        words.get = partial(get, system)

    @lru_cache(maxsize=8192)
    def lookup(key):
        row = packed.frequency(key)
        return Entry(*row) if row is not None else None

    entries._lookup = lookup


def worker(args):
    from transliterasi_jawa import lexicon, transliterate

    db = lexicon.compiled()
    if db is None:
        raise RuntimeError("Build the stock SQLite dictionary first")
    entries = lexicon.default().entries
    if args.worker == "packed":
        install(args.data.read_bytes(), db, entries)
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
    lines = json.load(sys.stdin)
    transliterate(lines[0], args.traditional)
    start = perf_counter()
    results = [transliterate(line, args.traditional) for line in lines]
    elapsed = perf_counter() - start
    print(json.dumps([elapsed, hashlib.sha256(json.dumps(results).encode()).hexdigest()]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--traditional", action="store_true")
    parser.add_argument("--corpus", choices=("review", "wikipedia"), default="review")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--worker", choices=("packed", "sqlite"), help=argparse.SUPPRESS)
    args = parser.parse_args()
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
    corpus = ROOT / "data" / "eval" / f"{args.corpus}.txt"
    lines = corpus.read_text(encoding="utf-8").splitlines()
    inputs = json.dumps([to_aksara(line, args.traditional) for line in lines]).encode()
    digests = set()
    for n in range(args.repeat):
        for mode in reversed(timings) if n % 2 else timings:
            raw = subprocess.check_output(command + ["--worker", mode], input=inputs)
            elapsed, digest = json.loads(raw)
            digests.add(digest)
            if len(digests) != 1:
                raise ValueError("dictionary output mismatch")
            timings[mode].append(elapsed)
            print(f"{mode} {elapsed:.3f} s", flush=True)
    for mode, times in timings.items():
        print(f"{mode} median {median(times):.3f} s")
    print("SHA-256", digests.pop())


if __name__ == "__main__":
    main()
