# Shared transliteration examples

[conformance.json](conformance.json) is a UTF-8 array of independent cases.
Each case has a stable `id`, an `operation` from the public Python API, an
`input` string, a `settings` object, and the exact `expected` string. Omitted
settings use library defaults. The `rationale` describes the behavior under
test. Use `tags` to select subsets.

1. Call the operation with the input and settings.
2. Compare the result with the expected string, including case, normalization,
   punctuation, invisible characters and line endings. Do no preprocessing.
3. For writing operations, check that the result contains no U+200B.
4. If `inverse` names another operation, call it on the actual output with the
   same settings. Require the exact original input. A null inverse makes no
   round-trip claim.

The pair `read-ambiguous` and `write-ambiguous` illustrates why direction
matters. Both *maos* and *mahos* become ꦩꦲꦺꦴꦱ꧀. The reader prefers *maos*.

Use JSON Unicode escapes for invisible characters and intentionally decomposed
combining marks. Keep other text in NFC. Write new examples independently and
keep private reference material out of this file. These fixtures test parity
between implementations. Use the separate evaluations in the
[roadmap](../../ROADMAP.md#linguistic-accuracy) to assess linguistic accuracy.

Run the Python reference with `python -m pytest tests/test_conformance.py`.
Repeat with `TRANSLITERASI_JAWA_ICU4X=0` and PyICU installed to test the
optional backend.

## Comparing dictionary implementations

Run the entire corpus against each dictionary representation. Include the
paired cases for raw and normalized writing of *opo*, and the same doubled
consonant read under both spelling systems. A lookup keyed only by the
aksara string can silently choose the wrong reading.

The Python tests also apply the same examples to the corresponding
`Transliterator` methods and check coverage of original and output text
for both analysis methods. The standalone Latin segmenter and raw
`to_aksara` have no configured equivalent.
