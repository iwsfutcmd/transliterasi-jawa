# transliterasi-jawa

Aksara Jawa to Latin with word spaces: the transforms of
[cldr-rbt](https://github.com/iwsfutcmd/cldr-rbt) (a submodule in `vendor/cldr-rbt`), then a
dictionary-based segmenter. See [README.md](README.md).

## Rules

- **Git: commit and push straight to `main`.** No pull requests (the owner's choice).
- **A space only where it is well defended.** A missing space is better than a space inside a
  word (the owner's rule for the transforms, and for this). Measure every change to the segmenter
  with `python tools/evaluate.py` and report the false spaces, not only the ones found.
- **Robson & Wibisono: a word list only.** `data/rw.txt` holds the Javanese words of the
  dictionary's bold runs and nothing else: no glosses, labels, phrases or example sentences (the
  owner judges a bare word list fair use). Never commit the EPUB, text from it or anything
  else out of a book. The book is in the owner's library (the bookshelf repo): fetch it to
  `~/books-cache`, run `tools/rw_words.py`, and evict it when done.
- **Check every new source's spelling before counting it.** Sources other than Robson &
  Wibisono may write final -a as -o (*opo*), the pre-1972 spelling (*djawa*), no accents, or
  another language altogether. Run `python tools/orthography.py report` on it, look at what it
  flags, and count it through the same checks (as `count_wikimedia.py` and `count_leipzig.py`
  do). Extend the checks when a source shows a new pattern.
- **Leipzig data is CC BY**: `data/leipzig.tsv` keeps that licence and its attribution.
- **Wikimedia data is CC BY-SA 4.0**: `data/wikimedia.tsv` and `data/eval/wikipedia.txt` keep
  that licence and its attribution in the README.
- **Unicode:** NFC; write invisible characters as `\u` escapes in source and data; sort word lists
  with ICU collation; keep words in their own script.
- Everything must work for any input: aksara in any spelling, Latin with or without accents.

## Working here

- Tests: `python -m pytest`. Measurement: `python tools/evaluate.py [--show N]`.
- After changing cldr-rbt, update the submodule (`git -C vendor/cldr-rbt pull origin main`) and
  measure again.
- Data is rebuilt with `tools/count_wikimedia.py`, `tools/count_leipzig.py`, `tools/rw_words.py`,
  `tools/build_lexicon.py` and `tools/sample_heldout.py`, in that order (their docstrings say
  how).
