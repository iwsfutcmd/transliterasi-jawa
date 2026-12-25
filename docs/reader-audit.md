# Where the reader misses spaces

Keep the default boundary margin. On Wikipedia, removing it recovered
2,412 of 3,608 missed Simplified boundaries and 2,153 of 3,032 missed
Traditional boundaries. That also added about one false space for every
four additional correct boundaries. The same trade-off appears in the
review corpus and on the odd Wikipedia lines outside the tuning set.

## Reproduce the audit

Run these commands with stock ICU4X. The baseline here is `330814c` with
cldr-rbt `7e1da25`. The JSON contains only counts unless you request
examples with `--show N`. Examples can include the full input and readings.

```sh
python tools/audit_reader.py
python tools/audit_reader.py data/eval/review.txt
```

The audit uses the raw writer and the all-sentence aligned metric from
[evaluate.py](../tools/evaluate.py). It compares the default reader with a
second reader whose boundary margin is zero. That lets the cheapest path
keep cuts even when another path nearly ties it. The remaining settings,
including the preference for frequent whole words, stay fixed.

| Corpus | System | Boundaries | Found | False | Recovered | Lost | Missed by both | False at zero |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wikipedia | Simplified | 23,731 | 20,123 | 154 | 2,412 | 6 | 1,196 | 733 |
| Wikipedia | Traditional | 23,731 | 20,699 | 173 | 2,153 | 9 | 879 | 728 |
| Even | Simplified | 11,912 | 10,143 | 69 | 1,180 | 2 | 589 | 347 |
| Even | Traditional | 11,912 | 10,428 | 82 | 1,055 | 4 | 429 | 358 |
| Odd | Simplified | 11,819 | 9,980 | 85 | 1,232 | 4 | 607 | 386 |
| Odd | Traditional | 11,819 | 10,271 | 91 | 1,098 | 5 | 450 | 370 |
| Review | Simplified | 523 | 459 | 1 | 42 | 0 | 22 | 11 |
| Review | Traditional | 523 | 472 | 1 | 36 | 0 | 15 | 10 |

Found and false count the default reading. Recovered and lost count correct
boundaries gained and lost at zero margin. Each input boundary missed by
default is either recovered or missed by both. Numbering starts at one and
ignores blank lines. Spelling and hyphenation can change with grouping,
so the two sets of aligned cuts need not be nested.

## What to investigate

Investigate the 1,196 and 879 persistent misses separately from uncertain
cuts. They can arise from candidate generation, whole-word shortcuts, path
costs or spelling recovery. The diagnostic alone cannot distinguish these.
Check changes on both partitions and report false spaces and changed letters
alongside any increase in recall.

The default reader changed previously correct letters in 16 Simplified and
14 Traditional sentences. Use `--show 30` and inspect `changed_correct_letters`
for each system. This measure follows the evaluator's letter skeleton,
which ignores case, accents, apostrophes and h.
