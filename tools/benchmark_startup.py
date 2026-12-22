"""Measure an installed wheel on Linux or macOS in fresh, isolated interpreters."""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter

# Both the result and performance matter. Each worker times one operation.
CASES = {
    "normalize": ("dheweke lungo", "dhèwèké lunga"),
    "segment": ("manganhati", "mangan ati"),
    "latin_to_aksara": ("tulisan", "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀"),
    "transliterate": ("ꦲꦶꦏꦶꦲꦤ", "iki ana"),
    "transliterate_jgst": ("ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀", "tulissan"),
}


def measure(name: str) -> None:
    import resource

    text, expected = CASES[name]
    os.environ["XDG_CACHE_HOME"] = os.devnull
    start = perf_counter()
    import transliterasi_jawa as jawa
    imported = perf_counter()
    fn = getattr(jawa, name)
    result = fn(text)
    first = perf_counter()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if result != expected:
        raise ValueError(f"{name}: {result!r} != {expected!r}")
    if name.startswith("transliterate"):
        from transliterasi_jawa._dictionary import Words
        if not isinstance(jawa.AksaraSegmenter().words, Words):
            raise RuntimeError("Install a release wheel with the precompiled dictionary")
    start_warm = perf_counter()
    for _ in range(100):
        fn(text)
    elapsed = perf_counter() - start_warm
    print(json.dumps({
        "import_ms": (imported - start) * 1000,
        "first_ms": (first - start) * 1000,
        "peak_mib": rss / (1024 ** 2 if sys.platform == "darwin" else 1024),
        "warm_us": elapsed * 1e6 / 100,
    }))


def benchmark(name: str, repeat: int) -> dict[str, float]:
    command = [sys.executable, "-I", __file__, "--worker", name]
    samples = [json.loads(subprocess.check_output(command)) for _ in range(repeat)]
    return {k: round(statistics.median(row[k] for row in samples), 2) for k in samples[0]}


def report(result: dict) -> str:
    lines = [
        "## Installed wheel performance",
        "",
        f"{result['platform']}, Python {result['python']}, {result['repeat']} fresh processes per operation.",
        f"Wheel size {result['wheel_mib']:.2f} MiB. First call includes import.",
        "",
        "| Operation | Import (ms) | First call (ms) | Peak RSS (MiB) | Warm call (µs) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, row in result["operations"].items():
        lines.append(f"| {name} | {row['import_ms']} | {row['first_ms']} | "
                     f"{row['peak_mib']} | {row['warm_us']} |")
    lines.extend(["", "Targets are under 100 ms, 50 MiB peak RSS and 10 MiB compressed."])
    return "\n".join(lines)


def regressions(result: dict, baseline: dict) -> list[str]:
    """Flag substantial differences for review. Runner load can affect timings."""
    warnings = []
    for name, row in result["operations"].items():
        old = baseline["operations"].get(name)
        if not old:
            continue
        for metric, margin in (("first_ms", 0.25), ("peak_mib", 0.15), ("warm_us", 0.25)):
            if row[metric] > old[metric] * (1 + margin):
                warnings.append(f"{name} {metric} increased from {old[metric]} to {row[metric]}")
    if result["wheel_mib"] > max(10, baseline["wheel_mib"] * 1.05):
        warnings.append(f"Wheel size increased to {result['wheel_mib']:.2f} MiB")
    return warnings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", nargs="?", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--worker", choices=CASES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.platform not in ("linux", "darwin"):
        parser.error("RSS measurements require Linux or macOS")
    if args.worker:
        return measure(args.worker)
    if not args.wheel or not args.wheel.is_file() or args.repeat < 1:
        parser.error("supply the installed wheel file and a positive repeat count")
    result = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "commit": os.environ.get("GITHUB_SHA"),
        "repeat": args.repeat,
        "wheel": args.wheel.name,
        "wheel_mib": args.wheel.stat().st_size / 1024 ** 2,
        "operations": {name: benchmark(name, args.repeat) for name in CASES},
    }
    print(report(result))
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        print(f"\nCompared with {baseline['commit'] or baseline['wheel']}.")
        for warning in regressions(result, baseline):
            print(f"::warning::{warning}" if os.environ.get("GITHUB_ACTIONS") else warning)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
