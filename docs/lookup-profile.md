# Dictionary lookup profile

The most expensive part of reading a long text in this sample was converting
candidate substrings on a reader cache miss. Of the dictionary operations,
the largest costs were Latin frequency checks and aksara word lookups. Both
mostly reject candidates. A portable dictionary needs a cheap way to prove
absence as well as exact matches for spelling, frequency and dictionary flags.

## Reproduction

From a source checkout with stock ICU4X and the bundled rules, run the following.

```sh
python tools/build_aksara_dictionary.py
python tools/profile_lookups.py --corpus wikipedia
python tools/profile_lookups.py --corpus wikipedia --traditional
```

The default corpus is the shorter review set. Each operation runs in a fresh
process. The tool opens the release database and prepares raw aksara inputs
before timing. Latin segmentation receives the original Latin corpus.
Each report includes the output digest. The reader digest uses the same
inputs and serialization as `tools/benchmark_dictionary.py`.

A call counts every request reaching a table after any higher-level caches.
An absent result includes cached negatives. Queries count calls minus hits
on the table's own LRU cache. Aksara word lookup has no table-level cache.
Lookup times include locking and decoding where applicable. The name timer
covers access to the cached tables and their first load. It excludes the
rest of name pronunciation. The uncached reader timer includes the transform
and its input preparation inside `AksaraSegmenter._read`.

## Sample measurements

On Apple Silicon with macOS 15.7.3, CPython 3.13 and stock ICU4X at
`4e58855`, one instrumented pass over 2,000 Wikipedia sentences gave the
following results. Probe overhead, filesystem caches and machine load affect
these timings. Use the counts for choosing workloads and separate benchmarks
for throughput comparisons.

| Reader | Elapsed | Uncached reader | Four dictionary tables |
| --- | ---: | ---: | ---: |
| Simplified | 40.70 s | 30.35 s | 3.67 s |
| Traditional | 36.65 s | 30.61 s | 2.11 s |

| Reader | Table | Requests | Absent | SQL queries | Time |
| --- | --- | ---: | ---: | ---: | ---: |
| Simplified | Latin frequency | 1,089,696 | 1,040,768 | 910,279 | 1,829 ms |
| Simplified | Aksara words | 504,710 | 479,752 | 504,710 | 1,476 ms |
| Simplified | Normalization forms | 164,868 | 158,312 | 62,482 | 181 ms |
| Simplified | Learned readings | 59,188 | 58,698 | 59,188 | 180 ms |
| Traditional | Latin frequency | 734,523 | 689,766 | 605,656 | 1,100 ms |
| Traditional | Aksara words | 528,974 | 504,105 | 528,974 | 1,005 ms |
| Traditional | Normalization forms | 261 | 200 | 236 | 1 ms |
| Traditional | Learned readings | 0 | 0 | 0 | 0 ms |

Standalone normalization made 82,838 requests for forms, with 73,547 cache
hits. Latin segmentation made 78,265 frequency requests in Simplified mode,
with 42,578 cache hits. The Simplified writer made 65,705 requests for
learned readings, with 29,978 cache hits. Its 6,587 name table accesses
took about 2 ms in total.

A separate run of `tools/benchmark_startup.py` on the 9.67 MiB release
wheel gave the following medians of three fresh processes per operation.
The first call includes import. These are short examples, so they do not
predict the memory use or throughput of an entire book.

| Operation | First call | Peak RSS |
| --- | ---: | ---: |
| Normalize | 54 ms | 32.1 MiB |
| Segment Latin | 54 ms | 34.8 MiB |
| Write aksara | 68 ms | 39.1 MiB |
| Read PUJL | 64 ms | 36.4 MiB |
| Read JGST | 57 ms | 36.0 MiB |

Prioritize Latin frequencies and aksara words for a byte-buffer experiment.
Keep the existing writer data and compare output digests in both orthographies.
Even eliminating lookup time entirely would leave most reader work in place.

## Skipping unreachable word starts

The aksara reader visits proposed word starts from left to right. A start
becomes reachable when a known or unknown candidate connects it to a
reachable earlier start. By the time the reader reaches a start, it has
seen every possible incoming candidate. If none connects it to the beginning
of the run, its forward cost is infinite. Reading spans from there cannot
change either the cheapest path or the cost of crossing any boundary.

With stock ICU4X and cldr-rbt `7e1da25`, the same 2,000 Wikipedia sentences
gave the following counts before and after skipping those starts. The output
digest for each orthography stayed identical.

| Reader | Uncached reads before | After | Aksara word lookups before | After |
| --- | ---: | ---: | ---: | ---: |
| Simplified | 544,262 | 508,939 | 504,710 | 472,131 |
| Traditional | 571,783 | 536,148 | 528,974 | 496,181 |

## Reusing candidate readings

The reader often asks for overlapping spans of the same run. At a boundary
between two ordinary open syllables, the bundled ICU4X rules can read the
parts independently. Reuse the existing bounded cache for both parts, then
concatenate their readings without inserting a word boundary. The original
span still goes through the same dictionary lookups and scoring.

The check excludes contexts where a cut can change how the rules treat
ha, nga, pangkon, taling or doubled consonants. Mixed text, longer spans,
PyICU and changed rule files use the whole transform. The two SHA-256
values in `aksara_segment.py` identify the reviewed XML files with line
endings normalized. Before updating either hash, check the new contexts
in the rules and compare the candidate readings again. The review test
compares even the candidates that do not make the final path.

The following paired runs used the 2,000 Wikipedia lines on Apple silicon,
CPython 3.13, SQLite, stock ICU4X and cldr-rbt `7e1da25`. Each run used a
fresh process, prepared inputs and one warm-up line. The count measures
actual calls to the transform from the reader. Times are from one pass
per configuration and include segmentation and spelling recovery.

| Reader | Calls before | Calls after | Time before | Time after | Peak RSS before | Peak RSS after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Simplified | 508,939 | 189,523 | 22.025 s | 11.821 s | 121.1 MiB | 123.4 MiB |
| Traditional | 536,195 | 208,314 | 20.931 s | 10.185 s | 102.3 MiB | 107.9 MiB |

Output hashes matched for each orthography. The complete reports from
`python tools/evaluate.py` were identical. On the aligned Wikipedia test,
Simplified recovered 20,123 of 23,731 boundaries with 154 false spaces.
Traditional recovered 20,699 with 173 false spaces. On the 156 review
sentences, each orthography produced one false space.
