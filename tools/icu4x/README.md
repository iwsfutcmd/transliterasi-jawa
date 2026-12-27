# ICU4X backend

The Python library and CLI use stock ICU4X. The Rust extension uses the
experimental transliteration API from `icu_experimental`, pinned through
`Cargo.lock`. Each thread compiles each transform on first use. ICU4X and
PyICU keep separate caches of the generated aksara dictionary.

## Build and test

Use a Python 3.10+ environment with Rust and Cargo. Run these commands from
the repository root with the submodules initialized (`git submodule update --init`).

```sh
python -m pip install -e '.[test]'
python -m pytest -q
python -m pip wheel . --no-deps -w dist
```

The wheel includes the engine, word lists and rules. To test a wheel in a
fresh environment, install it and run the CLI outside the checkout. The
target machine only needs a compatible Python and platform.

```sh
python -m pip install dist/transliterasi_jawa-*.whl
python -m transliterasi_jawa --to-aksara --no-adeg "dheweke lungo"
python -m transliterasi_jawa "ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ"
```

## Compare the engines

Install `python -m pip install -e '.[pyicu]'` to add PyICU. A source build
of PyICU may require ICU4C development libraries. To use it, set
`TRANSLITERASI_JAWA_ICU4X=0` before starting Python. Unset the variable
to return to stock ICU4X. The vendored CLDR runner imports PyICU, so both
bindings are needed to run the comparison. The second command uses ICU4X
for every forward and inverse step.

```sh
python vendor/cldr-rbt/tools/test_transforms.py
python tools/icu4x/check.py
TRANSLITERASI_JAWA_ICU4X=0 python tools/icu4x/benchmark.py
TRANSLITERASI_JAWA_ICU4X=1 python tools/icu4x/benchmark.py
```

Each benchmark reports the median of three timed passes after a warm-up
and a digest of the output. It writes 2,000 Wikipedia sentences in each
spelling and reads them back with each reader. The segmented readers can
take several minutes.

## Archived rule index experiment

The [patch](rule-index.patch) and its build helper stay in the checkout.
The normal wheel and source distribution exclude both files. To reproduce
the experiment, use a separate virtual environment with Python 3.12+,
Git, Rust and Cargo.

```sh
python -m pip install build pytest
python tools/icu4x/build_indexed.py
python -m pip install dist/icu4x-indexed/transliterasi_jawa-*+indexed-*.whl
python -m pytest -q
```

The helper patches a temporary copy of the locked crate and builds a
separate `+indexed` version of the full package. It leaves Cargo's cached
sources intact. Use a fresh `XDG_CACHE_HOME` when comparing dictionary
generation across builds.

The stock matcher tries rules sequentially at each cursor position. The
patch builds a bit mask for each possible low byte of the first Unicode
scalar of a rule's key. Each block of up to 64 rules uses 2 KiB per thread.
Rules with an ambiguous start stay eligible for every character. Collisions
can add candidates. The original matcher still checks each candidate in
source order, including both contexts, and handles all replacements. The
patch needs review on each ICU4X upgrade.

## Comparison on Apple Silicon

PyICU 2.17 (ICU4C 78.2) and both release builds of `icu_experimental` 0.7.0
agreed on all 20,000 outputs under CPython 3.13. Times are seconds per
2,000 sentences after warm-up, measured in separate runs on the same Mac.
The indexed column uses the final wheel with the build jobs finished.

| Spelling | Function | PyICU | Stock ICU4X | Indexed ICU4X |
| --- | --- | ---: | ---: | ---: |
| Simplified | `to_aksara` | 0.090 | 1.464 | 0.121 |
| Simplified | `to_latin` | 0.033 | 0.599 | 0.042 |
| Simplified | `latin_to_aksara` | 0.831 | 2.651 | 0.889 |
| Simplified | `transliterate` | 8.988 | 36.748 | 9.991 |
| Simplified | `transliterate_jgst` | 9.325 | 36.315 | 9.977 |
| Traditional | `to_aksara` | 0.132 | 1.719 | 0.145 |
| Traditional | `to_latin` | 0.035 | 0.575 | 0.045 |
| Traditional | `latin_to_aksara` | 1.089 | 3.483 | 1.152 |
| Traditional | `transliterate` | 5.429 | 32.141 | 5.825 |
| Traditional | `transliterate_jgst` | 5.829 | 33.442 | 6.541 |

All three passed the 1,884 direct examples and 985 round trips at cldr-rbt
revision `12923122`. They also agreed on every one of the 1,113
KAJ 2021 examples, with 1,044 exact matches and 1,099 matches after allowing
for all spelling conventions. No convention counts changed.

## First use and memory

After installing a wheel built with the precompiled dictionaries, run
`python -I tools/benchmark_startup.py dist/*.whl --output startup.json` on
macOS or Linux with the same interpreter. Add `--baseline earlier.json` to
compare a previous run on the same machine. Keep only the wheel under test
in the directory. Use `--repeat 7` for a longer run.

Each operation runs in three fresh processes by default. The report gives
medians for package import, import plus the first call, peak resident memory
through that call, and the mean time per call over 100 further repetitions
of the same example. This measures cached calls. For sustained reading on
diverse text, use `tools/benchmark_dictionary.py`.

Linux CI saves the JSON and compares it with the most recent successful
push to main when available. A rise over 25% for latency or 15% for peak
memory produces a warning. A wheel over 10 MiB that grows by more than 5%
also triggers a warning. Recheck on comparable hardware before treating a
timing change as a regression. Incorrect outputs fail the run.
