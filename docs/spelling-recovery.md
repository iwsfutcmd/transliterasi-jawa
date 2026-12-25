# Reader spelling recovery

The Wikipedia evaluation at `330814c` found 16 Simplified and 14 Traditional
sentences where the transform recovered the original letters and the reader
then changed them. These counts use the letter skeleton in
[the evaluator](../tools/evaluate.py), which ignores case, accents,
apostrophes and h. A difference can be a valid spelling variant.

## Review of all 30 changes

Numbers refer to nonblank lines of `data/eval/wikipedia.txt`, starting at 1.
Each entry compares the raw reading and the spelling of the affected span.

| Pattern | Simplified lines | Traditional lines |
| --- | --- | --- |
| A glide given a more frequent spelling | 194, 886, 981, 1418, 1423, 1751, 1950 | 26, 194, 705, 886, 981, 1418, 1423, 1751, 1950 |
| Initial a lost before a nasal cluster | 666, 1199, 1439 | 500, 666, 1199, 1439 |
| Final l followed by lan read as a suffix | 86, 118, 931, 1066, 1889 | — |
| Repeated ng across a word boundary read once | 488 | — |
| Doubled consonant after layar read twice | — | 1525 |

Traditional writing doubles a consonant after layar within a word. If the
segmenter considers a boundary just before or inside the pair, it can lose
the preceding r when it reads each piece separately. Even when it decides
against inserting a space, it can retain an extra consonant. Read those
pieces together when the transform itself folds the pair. This covers
letters with a rekan mark as well as ordinary consonants. Keep the path
costs and boundary decisions unchanged.

## Why keep ambiguous Simplified readings

A trial rejected a guessed -an derivative when only the base ending in l
was in the lexicon. It recovered five Wikipedia boundaries without adding
false spaces there. But it also split plausible derivatives in the held-out
Wikimedia samples, including *dicekelan*. Those samples contain automatically
segmented words, so they provide counterexamples to inspect rather than a
gold standard for spaces. The reader keeps the original choice. Distinguishing
these readings needs evidence from the surrounding words.

For glide and nasal spellings, the same aksara can represent different
Latin spellings. Always preserving the raw reading would discard legitimate
spelling recovery. Check alternatives on the full corpus, including sentences
in which the raw letters were wrong, before changing those preferences.

## Verification

With the same 2,000 Wikipedia inputs, the Traditional reader now recovers
the original letters in 1,696 sentences, up from 1,692. Previously correct
letters change in 13 sentences, down from 14. It still finds 20,699 of
23,731 aligned boundaries with 173 false spaces. The Simplified and review
reports are unchanged. This is a reader-only change.
