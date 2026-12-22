# ICU4X portability and performance plan

This is the transform engine portion of the [project roadmap](../ROADMAP.md).

**Decision.** Ship stock ICU4X as the default engine for the Python library and
CLI. Keep PyICU available for workloads where speed matters. Keep the rule
index out of the standard build and pursue it upstream in
[ICU4X](https://github.com/unicode-org/icu4x).

**Status.** The [stock binding](../tools/icu4x/) is bundled with the Python
package. PyICU is optional. Timings below are from the Apple Silicon prototype. The stock and
indexed builds used the same seven XML transforms from
[cldr-rbt at 12923122](https://github.com/iwsfutcmd/cldr-rbt/tree/12923122e01a7557dcb6b5494bbda206876ffcb2).
Use this plan to track validation, release and performance work.

## 1. Ship the stock backend independently

- Keep the Python API, CLI, `CLDR_RBT` override and source XML unchanged.
  Use a private PyO3 extension to compile the rules with ICU4X. Pin the
  experimental transliteration API with Cargo.lock. Cache compiled transforms
  per thread because the Rust objects cannot cross threads. Invalidate a
  cached transform when the rules change under the same ID.
- Bundle the extension, word lists and all seven transforms in one wheel.
  Build from the source distribution as well as from a checkout. Keep Rust
  and Cargo as source-build requirements only. Verify a fresh wheel install
  outside the checkout with no PyICU, system ICU development files or Rust.
- Test the wheel and editable install on Linux, macOS and Windows, including
  the oldest supported CPython. Verify both directions and both spellings.
  The prototype passed locally on macOS ARM64 with CPython 3.13. Validate
  the other platforms before advertising wheel support.
- Keep PyICU in an optional extra and in the data tools that use ICU collation.
  The prototype selects PyICU with `TRANSLITERASI_JAWA_ICU4X=0` before import.
  Keep generated dictionaries separate by engine so a cache hit cannot
  conceal differences. Use the explicit PyICU option if a regression blocks
  a workload.

## 2. Preserve the baseline

These are median seconds for the same [2,000 Wikipedia sentences](../data/eval/wikipedia.txt)
on one Mac. Each measurement used a fresh process per engine, one warm-up
pass and three timed passes. Versions were PyICU 2.17 with ICU4C 78.2 and
release builds of `icu_experimental` 0.7.0. The writer includes normalization
and annotation. The readers include word segmentation.

| Operation | PyICU | Stock ICU4X | Indexed ICU4X |
| --- | ---: | ---: | ---: |
| Write Simplified | 0.831 | 2.651 | 0.889 |
| Write Traditional | 1.089 | 3.483 | 1.152 |
| Read Simplified as PUJL | 8.988 | 36.748 | 9.991 |
| Read Traditional as PUJL | 5.429 | 32.141 | 5.825 |
| Read Simplified as JGST | 9.325 | 36.315 | 9.977 |
| Read Traditional as JGST | 5.829 | 33.442 | 6.541 |

Repeat with the same corpus and rule revision. Run `to_aksara` and
`latin_to_aksara` on the Latin sentences. Feed the latter's output to
`to_latin`, `transliterate` and `transliterate_jgst`. Compare each output
exactly across engines. Also measure first-use latency, dictionary generation,
peak memory per thread and wheel size separately. Warm timings omit those costs.

| Check | Prototype result |
| --- | --- |
| Library tests | 246 passed |
| CLDR examples and round trips | 1,884 direct and 985 round trips passed |
| Five operations × two spellings × 2,000 sentences | 20,000 identical outputs |
| KAJ 2021 | 1,113 identical outputs across engines, 1,044 exact matches to the book and 1,099 with all conventions aside |

Agreement between engines and accuracy against the book answer different
questions. For each upgrade, run the project tests and the CLDR cases with
each engine, including every link of inverse chains. Run
[KAJ conformance](../tools/kaj_conformance.py) and the
[held-out page comparison](../tools/compare_bennylin.py) when the private
inputs are available. Record exact scores, scores with conventions aside
and the convention counts. Keep private inputs outside the repository.
Investigate any changed output before adopting a new engine version.

## 3. Take the rule index upstream

The stock matcher tries rules in order at every cursor position. Most fail
on the first character of the key. The prototype skips impossible candidates
before asking ICU4X to do the full match.

1. At compilation, split each rule group into blocks of 64. For each block
   store 256 masks of 64 bits, indexed by the low byte of a Unicode scalar.
   This costs 2 KiB per block for each compiled copy.
2. Mark possible first characters of the **key**, excluding preceding context.
   Follow required groups, captures and one-or-more repetitions. For small
   Unicode sets include code points and the first character of each string.
   If the prefix can be empty or is expensive or uncertain to resolve, set
   the rule's bit in every mask. A collision may add work. Missing a viable
   rule would change the result.
3. At each cursor position, visit blocks and set bits in source order. Let
   the existing matcher handle both contexts, replacements and cursor moves.
   After a replacement, look up candidates again at the new cursor.

Start an upstream proposal with a small Rust benchmark that isolates rule
matching from Python and segmentation. Include unrelated scripts and small
rule sets. Test low-byte collisions, rules spanning bit positions 63 and 64,
optional prefixes, Unicode set strings, overlapping matches, cursor resets
and nested transforms against the unmodified matcher.

If an upstream release includes the optimization, update the pinned crate,
repeat the comparisons and retire the local patch once verified. If the
memory cost or maintenance burden outweighs the gain, keep shipping stock
ICU4X with the PyICU option. Any local indexed build should remain a
separately versioned experiment.
