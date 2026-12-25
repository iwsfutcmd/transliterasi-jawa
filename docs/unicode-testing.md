# Unicode differential tests

From a checkout with the package and both backends installed, run the same
comparison as CI or replay a single case in strict mode.

```sh
python tools/fuzz_unicode.py --compare --cases 3000 --report-known
python tools/fuzz_unicode.py --compare --seed 342 --cases 1
```

Each case has an independent seed. It combines Latin and aksara words,
isolated marks, arbitrary Unicode scalars, NUL, supplementary characters,
joiners, and line endings. Surrogate code points are outside the UTF-8
domain. The tests check that analysis and direct conversions agree, spans
cover both strings, UTF-8 and UTF-16 offsets agree with encoded prefixes,
and randomly chunked input gives the same records as independent conversions
of whole lines. These checks run separately on each backend.

The comparison uses fresh processes and compares the converted strings
and streamed records. To inspect one backend's output, omit `--compare`.
Set `TRANSLITERASI_JAWA_ICU4X=0` to select PyICU for a single run.

## Five known differences

With icu_experimental 0.7.0 and ICU4C 78.2 the first 5,000 seeds differed
on the following inputs. A single rule, `[[:L:]] > X;`, reproduces the
underlying distinction. ICU4X replaces each scalar below with X. ICU4C
passes it through. Python 3.13 classifies each as unassigned. The different
letter classification can change how the adjacent text is converted.

| Seed | Scalar | Affected conversion |
| ---: | --- | --- |
| 342 | U+3E573 | Reading |
| 972 | U+3DFCA | Reading |
| 2378 | U+3D8E6 | Writing |
| 2563 | U+3FA71 | Writing |
| 2624 | U+3D8A1 | Reading |

Strict comparison fails on any difference. CI uses `--report-known` to
report these five seeds individually while still checking every invariant.
A difference is eligible only if the corresponding scalar is present,
is still unassigned and replacing it with U+FFFD makes the backends agree.
New seeds fail the job. Recheck the table when upgrading either engine.
