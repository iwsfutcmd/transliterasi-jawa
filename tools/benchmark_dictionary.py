"""Measure the installed reader in fresh processes, with identical prewritten inputs.

Run with each wheel's interpreter. Use a populated cache for the JSON baseline.
The first call includes the package import. The corpus timing excludes writing
the text in aksara, warming up the first call and computing output checksums.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter


def peak_mib() -> float:
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 ** 2 if sys.platform == "darwin" else 1024)


def measure(traditional: bool) -> None:
    lines = json.load(sys.stdin)
    start = perf_counter()
    from transliterasi_jawa import AksaraSegmenter, transliterate
    transliterate(lines[0], traditional)
    first = perf_counter() - start
    first_peak = peak_mib()
    start = perf_counter()
    output = [transliterate(line, traditional) for line in lines]
    elapsed = perf_counter() - start
    peak = peak_mib()
    storage = "JSON" if isinstance(AksaraSegmenter(traditional).words, dict) else "SQLite"
    digest = hashlib.sha256(json.dumps(output).encode()).hexdigest()
    print(json.dumps([storage, first, first_peak, elapsed, peak, digest]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--traditional", action="store_true")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    if sys.platform not in ("darwin", "linux"):
        parser.error("Peak memory measurements require Linux or macOS")
    if args.worker:
        return measure(args.traditional)
    from transliterasi_jawa import to_aksara

    command = [sys.executable, __file__, "--worker"]
    if args.traditional:
        command.append("--traditional")
    for corpus in ("review", "wikipedia"):
        path = Path(__file__).resolve().parents[1] / "data" / "eval" / f"{corpus}.txt"
        lines = path.read_text(encoding="utf-8").splitlines()
        inputs = json.dumps([to_aksara(line, args.traditional) for line in lines]).encode()
        results = [json.loads(subprocess.check_output(command, input=inputs)) for _ in range(args.repeat)]
        storage, first, first_peak, elapsed, peak, digest = zip(*results)
        if len(set(digest)) != 1:
            raise RuntimeError("Inconsistent outputs across runs")
        print(f"{corpus} ({storage[0]}): first call {median(first)*1000:.0f} ms, {median(first_peak):.1f} MiB, "
              f"{median(elapsed):.3f} s for {len(lines)} sentences, {median(peak):.1f} MiB peak, "
              f"SHA-256 {digest[0]}", flush=True)


if __name__ == "__main__":
    main()
