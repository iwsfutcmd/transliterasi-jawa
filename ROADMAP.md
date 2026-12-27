# Roadmap for a portable Javanese transliterator

Make transliterasi-jawa a general-purpose reference implementation that a
Javanese speaker can use on a phone, a developer can embed in a website, and
a linguist can run over a corpus. Given the same text, settings and linguistic
data, all three should get the same result. All three should be able to work
offline.

Keep Python as the reference implementation while the project grows. Preserve
the linguistic defaults that make the library useful today. Insert a space only
when the evidence is strong. Leave an uncertain spelling alone. Judge the
aksara we write against what people actually wrote.

**Current status** — The [Python package](pyproject.toml) now defaults to
stock ICU4X. Latin normalization and segmentation work without loading either
engine. See the [quick start](README.md#quick-start) for the installed CLI,
and the [ICU4X plan](docs/icu4x-plan.md) for timings and the separate rule
index experiment. Release publication and the other distribution channels
below remain future work.

## Repository scope

Keep the conversion engine, library APIs, tests, build tooling and the data
derived from the word lists here. The word lists and the owner's rulings are
in [Katantra](https://github.com/iwsfutcmd/katantra), a submodule. The existing CLI remains available for compatibility. New user
interfaces, standalone applications, browser demos and integrations belong
in separate repositories that consume the library. The sections below describe
the broader ecosystem as well as the library's own plans.

## Delivery order

Phases 1 to 4 are built; publishing the packages is still to do.

| Phase | Priority | Deliverable | How to tell it works |
| --- | --- | --- | --- |
| 1. Python usability | Immediate | Lazy engine imports, a CLI entry point, installable wheels, quick start and cross-platform CI | A new user can install a wheel and convert text outside the checkout. Latin-only operations work with both transform engines unavailable. |
| 2. Resource efficiency | Immediate | Reproducible, precompiled dictionaries with on-demand lookup | First use works offline with a read-only home directory. Outputs agree with the reference. Publish time, memory and size measurements. |
| 3. Stable interface | High | A configured engine, source offsets, streaming, explanations and user dictionaries | Existing callers keep their results. A batch, a stream and individual calls agree under documented boundary rules. |
| 4. Transform portability | High, feasibility tested | Validate all seven transforms and ship stock ICU4X with optional PyICU | Run the packaged backends against the same conformance suite on the supported platforms. |
| 5. Shared engine | Medium term | Incrementally share the core across Python, C and WebAssembly | Each port passes the same fixtures and can identify its engine, rules and data versions. |
| 6. Distribution | Medium term | PyPI, npm, standalone executables and an offline browser playground | Test actual release artifacts on clean machines and in an offline browser. |
| 7. Integrations | Longer term | Mobile keyboards, OCR, editors and Wikimedia applications | Demonstrate an integration with live input and one with document-scale input. |

Expand the [shared test corpus](tests/fixtures/conformance.json) and review
data licences before publishing release artifacts.

## 1. Make installation effortless

| Audience | Desired first experience |
| --- | --- |
| Python developer or notebook user | `pip install transliterasi-jawa` and import the library |
| Command-line user | `uv tool install transliterasi-jawa` and pipe UTF-8 text through `transliterasi-jawa` |
| JavaScript developer | `npm install transliterasi-jawa` and use the same engine in Node or the browser |
| Javanese speaker or student | Open a webpage, type or paste text, copy the result |
| Desktop user | Download a standalone executable for their platform |
| Mobile developer | Add a native package with the rules and dictionaries included |

End users should never have to initialize submodules, compile ICU manually or
find a separate dictionary download. Keep the source build documented for
contributors. Give the installed command and `python -m transliterasi_jawa`
the same flags, standard input handling and output. Preserve the distinction
between words or phrases and running text with paragraph markers.

### Let Latin-only work run without ICU

[transforms.py](src/transliterasi_jawa/transforms.py) is the boundary for
rule execution. Load the selected engine on the first operation that needs
it. Keep package imports and CLI help cheap. Test these paths with imports
of both backends blocked.

| Operation | Work needed |
| --- | --- |
| Latin normalization, dictionary lookup and taling recovery | Defer engine loading. These operations can use lexical data directly. |
| Morphology and Latin word segmentation | Precompute the spelling information that [andhahan.texts()](src/transliterasi_jawa/andhahan.py) derives by converting lexicon entries to JGST. |
| Aksara segmentation, writing, reading and JGST conversion | Retain a compatible rule engine and the seven CLDR transforms. Load only the requested transforms. |

A temporary implementation matched **8,624 normalization inputs** and passed
**45 selected segmentation tests** without ICU. The extra morphological
data took **371 KiB uncompressed**. Reproduce those results in CI and extend
the check to the full segmentation evaluation. A wheel that bundles ICU4X
solves installation. Lazy loading and precomputed morphology separately let
Latin-only callers avoid engine initialization.

## 2. Reduce startup time and memory

The first obstacle to a keyboard or browser port is loading hundreds of
thousands of entries before returning a single word. Measure this separately
from the time spent matching transform rules.

### Starting measurements

These were fresh Python processes on one Mac with the Python and PyICU
implementation. Each time includes startup and the first call.

| Operation | Elapsed | Peak memory |
| --- | ---: | ---: |
| Import | 48 ms | 25 MiB |
| Normalize Latin | 442 ms | 204 MiB |
| Write aksara | 677 ms | 217 MiB |
| Read aksara, empty cache | 8.25 s | 498 MiB |
| Read aksara, populated cache | 694 ms | 316 MiB |

[The aksara segmenter](src/transliterasi_jawa/aksara_segment.py) generates
217,544 Simplified entries and 203,956 Traditional entries in the measured
revision. The JSON cache takes about 21 MiB on disk. Reading that file still
creates a large collection of Python objects.

A separate, paired experiment moved just this dictionary into a prebuilt
SQLite database. Compare the two columns within this experiment. The
fresh-process measurements above used a different run.

| Measurement | Cached dictionary | SQLite prototype |
| --- | ---: | ---: |
| First transliteration | 625 ms | 402 ms |
| Peak memory at first transliteration | 287 MiB | 116 MiB |
| Process the [156 review sentences](data/eval/review.txt) | 911 ms | 918 ms |
| Outputs differing from the reference | Reference | 0 |

The benefit was lower memory and faster first use. Steady-state processing
was slightly slower. Recheck this trade-off on longer texts before settling
on a format.

### Precompiled dictionary results

The [release build](README.md#build-a-wheel-with-the-precompiled-aksara-dictionary)
can now include a read-only SQLite dictionary for stock ICU4X. Two independent
builds on the same Mac produced identical files. The generator compared all
421,500 entries, including counts, dictionary flags and preferred spellings.

| Stock ICU4X, Simplified | Populated JSON cache | Bundled SQLite |
| --- | ---: | ---: |
| macOS arm64 wheel | 3.0 MiB | 8.3 MiB |
| First review sentence, including import | 683 ms | 409 ms |
| Peak memory at first review sentence | 301.5 MiB | 130.0 MiB |
| Read 156 review sentences | 1.208 s | 1.199 s |
| Read 2,000 Wikipedia sentences | 35.183 s | 37.230 s |

These are medians of three fresh Python 3.13 processes on Apple Silicon.
First use was faster and used less memory. Reading the longer corpus took
about 6% longer. Both corpora produced identical output digests. The full
segmentation evaluation also matched in both spellings, including changes
to letters. On Wikipedia the reader recovered 20,123 Simplified and 20,699
Traditional boundaries out of 23,731, with 154 and 173 false spaces
respectively. On the review set it recovered 459 and 472 out of 523, with
one false space each.

To reproduce, install the two wheel variants in separate environments. Prime
the JSON cache by reading one word. From the checkout, run
`python tools/benchmark_dictionary.py` with each environment on macOS or
Linux and compare the SHA-256 digests. Repeat with `--traditional`. The
benchmark writes inputs before timing and reports the first call separately
from corpus processing. Run `python tools/evaluate.py` for accuracy scores
using the checkout's data.

### Build the dictionaries once per release

1. Turn the existing dictionary generator into a deterministic build step.
   Preserve each spelling's keys, counts, dictionary flags, preferred Latin
   spelling and tie-breaking rules. Generate the morphology table in the same
   pipeline.
2. Give the data its own version and format version. Record source checksums,
   the CLDR revision, generator version and settings. Rebuild twice and
   compare the logical contents. A custom `CLDR_RBT` checkout must never
   silently reuse data built for different rules.
3. Start with read-only SQLite and lazy lookups. Open only the requested
   spelling. Compare all entries with the Python generator, then measure
   [the review set](data/eval/review.txt) and
   [2,000 Wikipedia sentences](data/eval/wikipedia.txt). Count incorrect
   spaces and changed letters as well as successful recoveries.
4. Measure the remaining Latin lexicon, frequency tables, names and learned
   marks. Compare compact tries, finite-state transducers and memory-mapped
   binary dictionaries if SQLite misses the targets. Test a browser path
   that reads the same data from a byte buffer without a filesystem.
5. Ship the selected assets with each release. Treat any writable cache as
   optional. Test a first call in a fresh process without a network or a
   writable cache directory.

**Engineering targets for ordinary text** are under 100 ms to first useful
output, under 50 MiB working memory and under 10 MiB compressed for the
runtime distribution including linguistic data, excluding a large shared
runtime. Track import, first call, peak memory, sustained throughput and
download size independently. These targets still need validation on each platform.

## 3. Separate linguistic resources, engine and interfaces

Keep the language knowledge usable outside any one programming language.
The three layers should be independently testable.

| Layer | Responsibilities |
| --- | --- |
| Versioned linguistic resources | CLDR XML, dictionaries and frequencies, names, learned spelling conventions, morphology tables and rules, provenance (the word lists, names and learned spellings are Katantra's) |
| Engine | Unicode handling, normalization, segmentation, morphological analysis, orthographic annotation and transform execution |
| Interfaces | Python, CLI, JavaScript and WebAssembly, a C ABI, desktop and mobile bindings |

Use the existing Python implementation to specify behavior. Keep the XML
files in [cldr-rbt](https://github.com/iwsfutcmd/cldr-rbt) authoritative for
orthographic transforms. Document decisions that live in Python, including
where normalization may change a word, where the segmenter may insert a
space, and how names, hiatus and affixes affect writing. Keep them out of
individual frontends.

### WebAssembly feasibility

An isolated Rust build targeting `wasm32-unknown-unknown` embedded all seven
CLDR rule sets with stock ICU4X. A Node WebAssembly runtime instantiated it
without host imports. It passed 1,884 direct CLDR cases and 985 round trips.
The prototype occupied 798,456 bytes before compression and about 260 KiB
gzipped. This measures raw transforms only. Dictionary-backed segmentation,
normalization, spelling annotations and JGST spacing still run in Python.

The [byte-buffer prototype](docs/packed-dictionary.md) covers all five
SQLite lookup tables. The [experimental Rust core](rust/jawa-core/README.md)
reads this buffer directly and performs default Latin normalization on
native and WebAssembly targets. The full Python buffer uses more peak
memory and compresses slightly larger than SQLite. Keep SQLite in releases
and any interactive playground in a separate repository.

### Engine decision and alternatives

| Approach | Role in the plan | Trade-off |
| --- | --- | --- |
| Python and PyICU | Reference and optional fast path | Established behavior, but users may need an ICU4C development environment. |
| Python with a bundled binding to the ICU4C C API | Packaging alternative | A narrow binding can limit the API surface. It still needs native ICU libraries and data on every target. |
| Rust with ICU4C | Native alternative if an ICU4X compatibility gap appears | Reuses ICU4C semantics while retaining the distribution cost. |
| Rust with stock ICU4X | Chosen transform engine | All seven transforms worked unchanged in the prototype. The API is experimental and rule execution was slower. |
| Dedicated CLDR rule compiler and runtime | Contingency if the existing engines cannot meet a platform requirement | Offers control over size and embedding, with the highest semantic and maintenance risk. |

The stock ICU4X prototype matched PyICU on 20,000 outputs. On the same Mac,
reading 2,000 Traditional sentences as PUJL took 32.141 s with stock ICU4X,
5.429 s with PyICU and 5.825 s with the indexed experiment. Keep the index
separate and propose it upstream. The [backend plan](docs/icu4x-plan.md)
has the full timings, algorithm, edge cases and upgrade checks.

### Move one operation at a time

Keep Python as the reference for differential tests. The first Rust operation
is default PUJL normalization. Before integrating it, compare the cost of
loading the data, steady-state memory and end-to-end throughput through a
Python binding. Check spelling overrides and analysis offsets separately.
Port segmentation, morphology and annotation incrementally where profiling
or an embedding requirement justifies the work.

Expose a small native interface with explicit UTF-8 lengths, ownership,
errors and engine lifetime. Reuse the core through Python bindings and
WebAssembly. Keep user-facing applications in their own repositories.

If a custom compiler becomes necessary, inventory the exact subset used by
all seven XML files first. Compile at release time into portable rules.
Test Unicode sets and properties, variables, captures and backreferences,
both contexts, precedence, cursor movement and reprocessing, multiple
passes, normalization and script filters. A sequence of regular expression
substitutions can change the result when the cursor moves back into earlier
output. Use ICU4C as the comparison engine for that work.

## 4. Make the API easier to use

The [current API](src/transliterasi_jawa/__init__.py) distinguishes raw
transforms from dictionary-assisted operations. Preserve that distinction
for existing callers. For instance, both of these results are intentional.

```python
import transliterasi_jawa as jawa

jawa.to_latin("ꦲꦶꦏꦶꦲꦤ")       # "ikihana" from the transform alone
jawa.transliterate("ꦲꦶꦏꦶꦲꦤ")  # "iki ana" with word boundaries
jawa.normalize("dheweke lungo")  # "dhèwèké lunga"
jawa.latin_to_aksara("dheweke lungo")  # "ꦝꦺꦮꦺꦏ꧀ꦏꦺꦭꦸꦔ"
```

The [configured interface](README.md#reuse-settings-across-conversions)
lets callers choose spelling, normalization and segmentation once.

```python
engine = jawa.Transliterator(
    orthography="traditional",
    normalize=True,
    segment=True,
)
written = engine.to_aksara("tulisan")
reading = engine.to_latin(written)
letter_by_letter = engine.to_jgst(written)
```

The module-level functions retain their defaults. [Batch and streaming
conversions](README.md#convert-batches-and-streams) support independent
records and arbitrary chunks with a line boundary policy.
[Personal dictionaries](README.md#use-a-personal-dictionary) can override
Latin normalization and aligned aksara readings per instance.
[Source ranges and reasons](README.md#inspect-decisions-and-source-positions)
cover those stages, final aksara writing and JGST in code points, UTF-8
bytes and UTF-16 code units. The final two stages verify word-level ranges
and group a line if context prevents alignment. Finer ranges and evidence
for morphological derivations remain future work.

| Capability | Behavior to specify and test |
| --- | --- |
| Script detection | Identify Latin and aksara runs, carry punctuation and numbers through mixed documents, and allow an explicit direction for ambiguous text. |
| Batch and streaming | Process a list or iterator without loading a whole book. Retain context across arbitrary chunks. Test splits inside a word and before a combining mark. |
| Custom dictionaries and spelling overrides | Support regional words, personal names and editorial policy. Document precedence and isolate overrides per engine. |
| Source offsets | Map output spans back to the original input through accent changes, normalization, inserted spaces and joined letters. Define half-open ranges and conversions between Unicode scalar, UTF-8 byte and UTF-16 positions. |
| Alternative readings | Show plausible word boundaries and spellings while keeping the conservative reading as the default. |
| Explanation mode | Report the evidence for a choice, including lexical lookup, morphological analysis, a spelling rule or a user override. Avoid building an explanation unless requested. |
| Strict and permissive modes | Distinguish malformed or incomplete input from unfamiliar vocabulary. Return useful locations in strict mode and preserve uncertain text in permissive mode. |

For example, a future extension of `engine.analyze_latin("koncone")` could expose an analysis
like this. The field names are illustrative. Check that the implementation
can actually support each explanation before promising it in the API.

```json
{
  "input": "koncone",
  "normalized": "kancané",
  "root": "kanca",
  "suffix": "né",
  "changes": ["final_o_to_a", "restore_taling"]
}
```

## 5. Make conformance permanent

Keep three questions separate. Does the engine implement the rules? Does a
new implementation agree with the reference? Does the reference reproduce
the spelling people use?

### Public fixtures and implementation parity

The [public examples](tests/fixtures/conformance.json) run on both Python
backends. Reuse the same [case format](tests/fixtures/README.md) in Rust,
JavaScript and other bindings. Each case explains the behavior it checks and
can name an inverse operation for an exact round trip. Escape invisible
characters and intentionally decomposed combining marks in JSON.

Cover Simplified and Traditional KAJ spelling, PUJL normalization, JGST and
reversible cases, historical and regional spellings, murda, mahaprana, swara,
dirgha, morphological doubling, names, loans and reduplication. Include
mixed scripts, composed and decomposed Unicode, joiners, invisible marks,
malformed input and incomplete syllables. Verify that generated aksara
introduces no U+200B word markers.

Run the CLDR examples and inverse chains with each backend, respecting one-way
exceptions. Compare every port with the Python reference even where the
reference disagrees with KAJ. Make intentional linguistic corrections in a
separate change with an explicit rationale and updated fixtures. Keep a
minimal regression case for every unexpected difference.

### Linguistic accuracy

Retain the separate, private Bookshelf-backed KAJ 2021 evaluation. The
prototype matched the reference on all 1,113 examples. Against the book,
the baseline from [the KAJ evaluator](tools/kaj_conformance.py) was as follows.

| Spelling | Exact | All conventions aside |
| --- | ---: | ---: |
| Simplified | 451 / 495 (91.1%) | 487 / 495 (98.4%) |
| Traditional | 593 / 618 (96.0%) | 612 / 618 (99.0%) |
| Overall | 1,044 / 1,113 (93.8%) | 1,099 / 1,113 (98.7%) |

Use the evaluator's definition of exact, including its treatment of NFC and
spacing marks. For writing changes, record exact and convention-adjusted
results, the convention counts and the [held-out page comparison](tools/compare_bennylin.py).
Keep private examples, source texts and access credentials out of the
repository and CI logs. A missing private benchmark should be reported as
unmeasured.

For segmentation, run [evaluate.py](tools/evaluate.py) and report false
spaces as well as boundaries found. For normalization, run
[evaluate_normalize.py](tools/evaluate_normalize.py) and report words
incorrectly given different letters as well as words restored. Preserve
the held-out partitions when regenerating resources.

### Continuous integration and releases

- Test Linux, macOS and Windows on x86-64 and ARM64 where practical. Cover
  the supported Python versions and multiple supported ICU versions. Use
  a wheel builder such as cibuildwheel to automate the platform matrix.
- Build a source distribution, build wheels from it, then install the actual
  artifacts in fresh environments. Exercise the CLI and API outside the
  repository. Verify that the standard install works offline after installation,
  with read-only resources and no existing cache.
- Fuzz Unicode input and stream boundaries. Check for crashes, hangs, lost
  text, offset errors and differences between backends. Retain reproducible
  seeds for failures.
- Record cold and warm performance, memory, dictionary size and artifact
  size with machine, runtime and data versions. Repeat timings under comparable
  load before deciding that a change is a regression.

## 6. Make the library accessible to Javanese users

### Documentation

Give the README a short path from installation to the first conversion in
each direction. Preserve the existing linguistic detail in linked documents.
Publish the quick start and user guide in English, Indonesian and Javanese,
with examples reviewed by speakers.

| Document | Reader's question |
| --- | --- |
| User guide | How do I type, paste, convert and export a passage? |
| Simplified and Traditional guide | Which spelling should I choose, and why do the results differ? |
| API and CLI reference | Which operation, settings, input format and error behavior do I need? |
| Linguistic specification | How do the rules, dictionary, names and morphology interact? |
| Evaluation guide | What do the scores measure, where does the library fail, and how can I reproduce the public tests? |
| Data provenance and licences | Where did each resource come from and what terms accompany it? |
| Contributor guide | How do I add a word, propose a rule, rebuild data and test a change? |

### Offline browser playground (separate repository)

Make the first browser release useful without programming. Render Latin
and aksara side by side with a Javanese font that shapes conjuncts correctly.
Support live conversion in both directions, Simplified and Traditional
spelling, JGST output and an optional normalization step. Let users compare
readings, reveal word boundaries, inspect spelling decisions, copy the result
and export a UTF-8 file.

Run conversion locally and cache the application, font, rules and dictionaries
for offline use. Test with networking disabled after first load. Keep boundary
highlights separate from the text placed on the clipboard. Exercise keyboard
navigation, small screens, long passages and editing in the middle of a word.

### Distribution and integrations

Choose an explicit software licence before general publication. Maintain a
separate inventory for the [linguistic data](README.md#data), generated
dictionaries, CLDR rules, native dependencies and fonts. Preserve the
Wikimedia and Leipzig attributions and review redistribution of the
Robson & Wibisono-derived word list and data built from it. Record which
assets are cleared for each distribution format.

Publish the Python package and standalone executables first. Package the
WebAssembly build for npm and use that same package in the playground.
Once the behavior is stable, pursue browser extensions, teaching materials,
website embeds, mobile keyboards, OCR correction, text editors and Wikimedia
tools. A keyboard needs responsive partial input and an easy way to undo a
choice. An OCR editor needs faithful source spans and alternatives. Use
both to test the API before committing to long-lived platform bindings.

## Next steps for the shared core

1. Measure startup, memory and cross-language overhead when Python calls
   Rust normalization. Compare the installed wheel with the SQLite baseline.
2. Extend the [public fixtures](tests/fixtures/README.md) to cover normalization
   overrides and source spans. Preserve the Python behavior for callers that
   use analysis.
3. Use the [lookup profile](docs/lookup-profile.md) to guide a segmentation
   prototype. Compare both orthographies with Python before changing defaults.
