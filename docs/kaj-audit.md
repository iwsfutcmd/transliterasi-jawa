# KAJ 2021 writer audit

Of 1,113 examples, 1,044 match exactly under the scorer's spacing rules.
Setting aside every convention leaves 14 differences. Six reflect the
library's chosen suffix spelling. Seven can be explained by differences
between the supplied Latin and aksara. One involves the order of ra and
layar. Keep the current defaults and score all 14 as mismatches.

| System | Examples | Exact | Joiners aside | Plain letters | Conventions aside | All aside |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Simplified | 495 | 451 | 455 | 481 | 481 | 487 |
| Traditional | 618 | 593 | 593 | 600 | 600 | 612 |
| Both | 1,113 | 1,044 | 1,048 | 1,081 | 1,081 | 1,099 |

The last two columns answer different questions. The first of them folds
the spellings of nc and nj and initial nasal clusters after simplifying
letter variants. The last uses [the full set of conventions](../tools/aksara_conventions.py),
including consonant doubling, glides and punctuation. This accounts for
18 more matches. The [broader comparison](../README.md#writing-aksara-against-kaj-2021)
covers the earlier levels and the evidence for the suffix policy.

## Where the 14 differences occur

Numbers count examples from 1 in the private dataset, ignoring comments
and blank lines. Pages refer to the PDF. Each example appears once.

| System | PDF pages | Examples | Difference after comparison |
| --- | --- | --- | --- |
| Simplified | 70–71 | 435, 437, 441, 450, 452, 456 | The reference uses ha after a closing k. The writer doubles k in five forms ending in -kaké and one in -kaken. |
| Simplified | 60 | 327 | The reference puts ra before layar. The writer puts layar before ra, as for a final r before a suffix. The comparison folds only the latter sequence. |
| Simplified and Traditional | 56, 117 | 276, 751 | The same Latin spelling appears in both systems. Its first e gives pepet where the reference has inherent a. |
| Traditional | 118, 130, 137 | 776, 940, 1011 | The Latin has unaccented e where the aksara indicate taling, twice in the last example. |
| Traditional | 138 | 1014 | Latin d gives da where the reference uses dha. |
| Traditional | 142 | 1072 | The writer represents the a after o. The reference omits that vowel. |

## Checks and interpretation

The stock ICU4X and PyICU scores and convention counts agreed on the
December 2026 snapshot with cldr-rbt `7e1da25`. Normalization left all 14
inputs unchanged. Neither writing the PUJL directly through the transform
nor switching orthography resolved any of them.

For the last four rows, changing only the indicated Latin letters in
memory and running the raw writer resolved all seven differences at the
last level. This diagnostic cannot establish which transcription is right.
Check the page images before changing the data. The reported scores always
use the unmodified inputs. For ra and layar, look for independent examples
of that ordering before generalizing the rule or folding both sequences.

## Reproduce locally

With the library and RapidFuzz installed, point the scorer at a local copy
of the examples. No network access or Node installation is needed for this run.

```sh
python tools/kaj_conformance.py "$KAJ_EXAMPLES" --ours-only --show 20 --show-level "all aside"
```

The display limit applies separately to each writer and system. Omitting
`--show-level` keeps the historical `conventions aside` filter, which shows
32 differences with a sufficiently high limit. Neither option changes the
scores. Keep terminal output private. Omit `--show` and use `--json` to save
aggregate scores and convention counts without example text.
