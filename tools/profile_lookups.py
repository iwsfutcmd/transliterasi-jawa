"""Profile dictionary queries on one public corpus in a fresh process per operation.

Use a checkout containing data/aksara.sqlite3 built by build_aksara_dictionary.py.
Times are instrumented wall times. For uninstrumented throughput and memory use
benchmark_dictionary.py and benchmark_startup.py.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
OPERATIONS = ("normalize", "segment", "latin_to_aksara", "transliterate")


@dataclass
class Probe:
    calls: int = 0
    absent: int = 0
    ns: int = 0

    def wrap(self, function):
        @wraps(function)
        def timed(*args, **kwargs):
            start = perf_counter_ns()
            result = function(*args, **kwargs)
            self.ns += perf_counter_ns() - start
            self.calls += 1
            self.absent += not result
            return result

        return timed

    def report(self, cache=None):
        info = cache.cache_info() if cache is not None else None
        return {"calls": self.calls, "absent": self.absent,
                "cache_hits": info.hits if info else 0,
                "queries": self.calls - info.hits if info else self.calls,
                "ms": round(self.ns / 1e6, 2)}


def measure(operation: str, lines: list[str], traditional: bool) -> dict:
    sys.path.insert(0, str(ROOT / "src"))
    import transliterasi_jawa as jawa
    from transliterasi_jawa import annotate, lexicon
    from transliterasi_jawa.aksara_segment import AksaraSegmenter

    db = lexicon.compiled()
    if db is None:
        raise RuntimeError("Build data/aksara.sqlite3 with stock ICU4X before profiling")
    options = {} if operation == "normalize" else {"traditional": traditional}
    if operation == "transliterate":
        lines = [jawa.to_aksara(line, traditional) for line in lines]
    # Include misses and count cache hits separately from SQL queries.
    # These replacements live only in this disposable worker.
    tables = {"forms": db.forms, "frequency": lexicon.default().entries}
    probes = {name: Probe() for name in (*tables, "words", "readings")}
    caches = {name: table._lookup for name, table in tables.items()}
    for name, table in tables.items():
        table._lookup = probes[name].wrap(table._lookup)
    words = db.words["T" if traditional else "S"]
    words.get = probes["words"].wrap(words.get)
    caches["readings"] = annotate.readings
    annotate.readings = probes["readings"].wrap(annotate.readings)
    names = Probe()
    annotate.names = names.wrap(annotate.names)
    raw = Probe()
    AksaraSegmenter._read = raw.wrap(AksaraSegmenter._read)

    fn = getattr(jawa, operation)
    start = perf_counter_ns()
    output = [fn(line, **options) for line in lines]
    elapsed = perf_counter_ns() - start
    return {"operation": operation, "lines": len(lines), "elapsed_ms": round(elapsed / 1e6, 2),
            "sha256": hashlib.sha256(json.dumps(output).encode()).hexdigest(),
            "lookups": {k: p.report(caches.get(k)) for k, p in probes.items() if p.calls},
            "name_table_calls": names.calls, "name_table_ms": round(names.ns / 1e6, 2),
            "uncached_reader_calls": raw.calls, "uncached_reader_ms": round(raw.ns / 1e6, 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", choices=("review", "wikipedia"), default="review")
    parser.add_argument("--traditional", action="store_true")
    parser.add_argument("--worker", choices=OPERATIONS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        path = ROOT / "data" / "eval" / f"{args.corpus}.txt"
        lines = path.read_text(encoding="utf-8").splitlines()
        print(json.dumps(measure(args.worker, lines, args.traditional)))
        return
    command = [sys.executable, __file__, "--corpus", args.corpus]
    if args.traditional:
        command.append("--traditional")
    results = [json.loads(subprocess.check_output(command + ["--worker", op])) for op in OPERATIONS]
    print(json.dumps({"corpus": args.corpus, "traditional": args.traditional,
                      "operations": results}, indent=2))


if __name__ == "__main__":
    main()
