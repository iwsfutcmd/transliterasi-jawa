"""Compare the experimental Rust core to the release SQLite data and Python normalizer."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path
from statistics import median
from struct import pack
from time import perf_counter

from build_packed_dictionary import HYPHENS, PAIRS, READINGS, ROOT, WORDS, decoded, latin_rows
from evaluate_normalize import SPELLINGS, respell
from fuzz_unicode import sample
from transliterasi_jawa import aksara_segment, normalize

CORE = ROOT / "rust/jawa-core"
WASM = "wasm32-unknown-unknown"


def cases(db):
    fixtures = json.loads((ROOT / "tests/fixtures/conformance.json").read_text(encoding="utf-8"))
    for case in fixtures:
        if case["operation"] == "normalize" and not case["settings"]:
            yield case["input"], case["expected"]
    for filename in ("review.txt", "wikipedia.txt"):
        lines = (ROOT / "data/eval" / filename).read_text(encoding="utf-8").splitlines()
        for label, how in SPELLINGS.items():
            for line in lines:
                if line.strip():
                    text = line if label == "as written" else respell(line, how)[0]
                    yield text, normalize(text)
    for seed in range(1000):
        text = sample(seed)[0]
        yield text, normalize(text)
    for (key,) in db.execute("SELECT key FROM latin ORDER BY key"):
        yield key, normalize(key)


def write_cases(db, path, bindings):
    # Lengths in bytes allow arbitrary text, including newlines and NUL.
    with path.open("wb") as out:
        out.write(bytes.fromhex(aksara_segment.checksum()))
        for pair in cases(db):
            for mode, binding in bindings.items():
                if binding(pair[0]) != pair[1]:
                    raise ValueError(f"{mode} binding disagrees on {pair[0]!r}")
            for s in pair:
                raw = s.encode()
                out.write(pack("<I", len(raw)) + raw)


def write_tables(db, path):
    # Keep expected fields independent of the packed record layout.
    def row(*fields):
        values = [str(x) for x in fields]
        if any(c in v for v in values for c in "\t\r\n"):
            raise ValueError("unexpected separator in dictionary")
        out.write("\t".join(values) + "\n")

    def variants(counts, reference=()):
        for text, count in counts.items():
            yield from (text, count, int(text in reference))

    with path.open("w", encoding="utf-8", newline="\n") as out:
        row("sum", *db.execute("SELECT frequency_sum FROM metadata").fetchone())
        for key, system, count, rw, spelling in db.execute(WORDS):
            row("word", key, system, count, rw, spelling)
        for key, count, rw, forms, native in latin_rows(db):
            row("frequency", key, count, rw)
            if forms is None:
                row("forms", key)
            else:
                total, counts, reference = forms
                row("forms", key, total, int(native), *variants(counts, reference))
        for key, counts in decoded(db, READINGS):
            row("readings", key, *variants(counts))
        for first, second in db.execute(PAIRS):
            row("pair", first, second)
        for key, offsets in decoded(db, HYPHENS):
            row("hyphens", key, *offsets)


def check(dictionary, tmp, wasm):
    from transliterasi_jawa.experimental import PackedNormalizer

    if aksara_segment.database() is None:
        raise RuntimeError("Build the stock SQLite dictionary for this checkout first")
    inputs, tables = tmp / "cases", tmp / "tables"
    source = aksara_segment.DATA / "aksara.sqlite3"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        write_cases(db, inputs, {
            "copied": PackedNormalizer(dictionary),
            "mapped": PackedNormalizer(dictionary, mmap=True),
        })
        write_tables(db, tables)
    flags = ["--release", "--locked", "--example", "parity"]
    corpus = ROOT / "data/eval/wikipedia.txt"
    lines = corpus.read_text(encoding="utf-8").splitlines()
    times = []
    for _ in range(5):
        start = perf_counter()
        results = list(map(normalize, lines))
        times.append(perf_counter() - start)
        del results
    print(f"Python median on {len(lines)} lines {median(times) * 1000:.1f} ms", flush=True)
    subprocess.run(["cargo", "run", *flags, "--", dictionary, inputs, tables, corpus],
                   cwd=CORE, check=True)
    if wasm:
        env = dict(os.environ, JAWA_DICT=str(dictionary), JAWA_CASES=str(inputs))
        subprocess.run(["cargo", "build", *flags, "--target", WASM], cwd=CORE, env=env, check=True)
        metadata = subprocess.check_output(
            ["cargo", "metadata", "--format-version=1", "--locked", "--no-deps"], cwd=CORE)
        target = Path(json.loads(metadata)["target_directory"])
        module = target / WASM / "release/examples/parity.wasm"
        subprocess.run(["node", "-e", """
            const mod = new WebAssembly.Module(require("fs").readFileSync(process.argv[1]));
            if (WebAssembly.Module.imports(mod).length) throw Error("unexpected Wasm imports");
            const {main} = new WebAssembly.Instance(mod).exports;
            if (main(0, 0) !== 0) throw Error("normalization mismatch");
            console.log("WebAssembly normalization passed with no host imports");
        """, module], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dictionary", type=Path)
    parser.add_argument("--wasm", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.dictionary.resolve(), Path(tmp).resolve(), args.wasm)


if __name__ == "__main__":
    main()
