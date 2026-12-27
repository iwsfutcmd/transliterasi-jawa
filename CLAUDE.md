# transliterasi-jawa

Javanese between aksara and Latin, liberal in what it takes and conservative in what it gives
(the owner's aim): aksara to Latin with word spaces (a dictionary-based segmenter that finds the
words in the aksara, with the lexicon written in aksara, and marks them with U+200B for the
transforms of [cldr-rbt](https://github.com/iwsfutcmd/cldr-rbt), a submodule in
`vendor/cldr-rbt`, to read), and Latin in any spelling to standard PUJL and on to aksara (a
dictionary-based normalizer, then murda, mahaprana and swara learned from aksara texts, then the
transforms). See [README.md](README.md).

## Rules

- **Git: commit and push straight to `main`.** No pull requests (the owner's choice).
- **A space only where it is well defended.** A missing space is better than a space inside a
  word (the owner's rule for the transforms, and for this). Measure every change to the segmenter
  with `python tools/evaluate.py` and report the false spaces, not only the ones found.
- **The same for the normalizer:** a word left as written is better than a word changed into
  another. Measure every change with `python tools/evaluate_normalize.py` and report the words
  given other letters, not only the ones restored.
- **Robson & Wibisono: a word list only.** `katantra/words/jv/rw.txt` holds the Javanese words of the
  dictionary's bold runs and nothing else: no glosses, labels, phrases or example sentences (the
  owner judges a bare word list fair use). Never commit the EPUB, text from it or anything
  else out of a book. The book is in the owner's library (the bookshelf repo): fetch it to
  `~/books-cache`, run `tools/rw_words.py`, and evict it when done.
- **Check every new source's spelling before counting it.** Sources other than Robson &
  Wibisono may write final -a as -o (*opo*), the pre-1972 spelling (*djawa*), no accents, or
  another language altogether. Run `python tools/orthography.py report` on it, look at what it
  flags, and count it through the same checks (as `count_wikimedia.py` and `count_leipzig.py`
  do). Extend the checks when a source shows a new pattern.
- **Leipzig data is CC BY**: `katantra/words/jv/leipzig.tsv` keeps that licence and its attribution.
- **Wikimedia data is CC BY-SA 4.0**: `katantra/words/jv/wikimedia.tsv`, `katantra/words/jv/aksara.tsv`,
  `katantra/words/jv/names_wikipedia.tsv` and `data/eval/wikipedia.txt` keep
  that licence and its attribution in the README.
- **Unicode:** NFC; write invisible characters as `\u` escapes in source and data; sort word lists
  with ICU collation; keep words in their own script.
- Everything must work for any input: aksara in any spelling, Latin with or without accents.
- **The aksara it writes are what matter most** (the owner's decision, December 2026): judge
  Latin to aksara against aksara people wrote, not only by the round trip. Measure every change
  to it with `python tools/compare_bennylin.py --held <held-out file> --to-aksara-only` (the
  pages) and `python tools/kaj_conformance.py <examples>` (KAJ 2021's examples: the note
  `nabu/notes/aksara-jawa/kaj2021-examples.txt` in the owner's library, fetched through the
  bookshelf repo's relay; never commit it or text from it). Report exact and every convention
  aside (`tools/aksara_conventions.py`), and the conventions table.
- **No U+200B in the aksara it writes** (the owner's decision, December 2026): a word mark
  blocks pasangan after a pangkon and changes nothing else in shaping, and line breaking and
  search do without it.

- **The word lists and the owner's rulings are Katantra's** (iwsfutcmd/katantra, `words/jv/`; the owner, December 2026: everything
  known about a language belongs there). `katantra/` is a Git submodule. Edit it in place, or let a tool write into it. First `git -C katantra switch main && git -C katantra pull` (a fresh checkout is on no branch); then
  `npm test` there, commit and push there, straight to its main; then `git add katantra` here names the new commit. Push there
  before here: nobody can fetch a commit that is only on this machine. In a cloud session, `add_repo` iwsfutcmd/katantra to push.
  An empty `katantra/` (a plain clone, a new worktree) needs `git submodule update --init`; after a pull, `git submodule update`.
  A new list needs its entry in `lists.json` (columns, sources, licence). `data/` has what is derived from them, and the test texts.

## Working here

- Tests: `python -m pytest`. Measurement: `python tools/evaluate.py [--show N]` (segmenter),
  `python tools/evaluate_normalize.py [--show N]` (normalizer), `python tools/evaluate_annotate.py
  <held-out file> [--show N]` (murda and swara; the file comes from `aksara_spellings.py --held`),
  `python tools/root_misses.py` (how the doubling rules find roots, against the aksara texts).
- Murda and swara follow what the aksara texts do (the owner's choice), in Traditional output;
  Simplified gets their swara. Murda for names (KAJ pp. 4-5) is the owner's call in
  `katantra/words/jv/murda.tsv` (revered: every letter; name: the first; not made yet: create it with
  the first ruling, and give it an entry in `lists.json`), passed to the transforms as ʺ and ʹ.
  `python tools/murda_candidates.py` lists the words the aksara texts write with murda, for review.
  Names are written in aksara as said (old spelling; -o for [ɔ] where the texts write a). The
  owner's names are in `katantra/words/jv/names.tsv` (as written, then as said); they win over the texts and
  Javanese Wikipedia's list.
- The owner's decisions on learned marks go in `katantra/words/jv/marks_override.tsv` (not made yet either); they win over
  the texts. `python tools/list_marks.py` lists every learned mark for review, and
  `python tools/swara_candidates.py` every word written with a swara at its start.
- A vowel after a (`hiatus.py`): ha for the words on a list (the owner's `katantra/words/jv/hiatus.tsv`, then
  the aksara texts, then Robson & Wibisono's words, then a derived word's root), swara or dirga
  mure for the rest (the owner's reasoning: native words are a closed class, loans and names an
  open one). A name the texts write with ha keeps ha in both systems (the owner's choice).
- After changing cldr-rbt, update the submodule (`git -C vendor/cldr-rbt pull origin main`) and
  measure again. The lexicon in aksara (`aksara_segment.py`) is made again by itself when the
  transforms or the data change (it is cached in `~/.cache/transliterasi-jawa` by checksum).
- Data is rebuilt with `tools/count_wikimedia.py`, `tools/count_leipzig.py`, `tools/rw_words.py`,
  `tools/build_lexicon.py`, `tools/sample_heldout.py`, `tools/aksara_spellings.py` (which
  segments with the lexicon) and `tools/wikipedia_names.py` (which checks with the aksara
  spellings), in that order (their docstrings say how).
