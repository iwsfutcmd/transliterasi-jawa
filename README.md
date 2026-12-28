# transliterasi-jawa

Javanese between aksara Jawa and Latin, liberal in what it takes and conservative in what it
gives:

- **aksara to Latin** (PUJL, the everyday Latin spelling of Javanese), with word spaces;
- **Latin in any spelling to standard PUJL**, and from there to aksara: *opo*, *dheweke*,
  *tahoen* become *apa*, *dhèwèké*, *tahun* before they are written ꦲꦥ, ꦝꦺꦮꦺꦏꦺ, ꦠꦲꦸꦤ꧀.

Either way, a change is made only where it is well defended; otherwise the text is left as it
is.

The [project roadmap](ROADMAP.md) covers smaller dictionaries, simpler APIs, offline
browser and mobile use, and shared accuracy tests.

Aksara Jawa write no spaces. The transforms in [cldr-rbt](https://github.com/iwsfutcmd/cldr-rbt)
put a space only where the aksara themselves show that a word ends, so most words run together:
*ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ* comes out *akuharepmangansega*. This package finds the rest in the aksara
themselves, with a dictionary written in aksara, and marks them with U+200B, which the transforms
read as a word space: *aku arep mangan sega*.

## Quick start

The library and CLI use **stock ICU4X** by default. A compatible wheel includes
the compiled Rust extension, word lists and all seven Javanese transforms.
It runs without Rust, PyICU or a system ICU installation. See the
[release wheel guide](docs/release-wheels.md) for CI artifacts and offline installation.

To build from source, use Python 3.10+, a current stable Rust toolchain with
Cargo, and the submodules (cldr-rbt, the transforms, and
[Katantra](https://github.com/iwsfutcmd/katantra), the word lists).

```sh
git clone --recurse-submodules https://github.com/iwsfutcmd/transliterasi-jawa
cd transliterasi-jawa
python -m pip install -e .
```

The installed command and `python -m transliterasi_jawa` accept the same flags.
Pass text as arguments or pipe UTF-8 lines into the command.

```sh
transliterasi-jawa 'ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ'                     # aku arep mangan sega
transliterasi-jawa --traditional 'ꦥꦱꦂꦏꦺꦴꦠ'            # pasar kota
transliterasi-jawa --latin manganhati                 # mangan ati
transliterasi-jawa --to-aksara --no-adeg tulisan      # ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀
printf 'dheweke lungo\n' | transliterasi-jawa --normalize  # dhèwèké lunga
```

Importing the package, asking for help, normalizing Latin spelling and
segmenting Latin text with the bundled data load neither native engine.
For Latin-only use from an initialized source checkout, you can skip the
build and run `PYTHONPATH=src python -m transliterasi_jawa --latin manganhati`.

```python
from transliterasi_jawa import breaks, transliterate, segment, normalize, latin_to_aksara
transliterate("ꦲꦶꦏꦶꦲꦤ")             # 'iki ana'
transliterate("ꦥꦱꦂꦏꦺꦴꦠ", traditional=True)  # 'pasar kota'
breaks("ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ")          # the aksara, with U+200B between the words
segment("akuharepmangansega")   # PUJL already: spaces only
normalize("dheweke lungo")      # 'dhèwèké lunga'
latin_to_aksara("dheweke lungo") # 'ꦝꦺꦮꦺꦏ꧀ꦏꦺꦭꦸꦔ'
latin_to_aksara("aku", paragraphs=True)  # '꧋ꦲꦏꦸ'
```

```sh
python -m transliterasi_jawa --normalize Konco-koncone padha mangan sego   # Kanca-kancané padha mangan sega
python -m transliterasi_jawa --to-aksara opo kabare                       # ꧋ꦲꦥꦏꦧꦂꦫꦺ
```

Set `CLDR_RBT` to use another checkout of the transforms. Run
`python -m pip install -e '.[test]'` for pytest or `python -m pip install -e '.[tools]'`
for data preparation, including PyICU for collation.
For the faster PyICU backend, run `python -m pip install -e '.[pyicu]'` and set
`TRANSLITERASI_JAWA_ICU4X=0` before starting Python. See the
[backend instructions and benchmarks](tools/icu4x/README.md).

Each line given to `--to-aksara` is a paragraph, and starts with pada adeg-adeg ꧋ as KAJ asks
(p. 29); `--no-adeg` leaves it out. The library leaves it out unless asked (`paragraphs=True`): a
word or a phrase is not a paragraph.

### Reuse settings across conversions

Create a `Transliterator` to choose spelling, normalization and word spacing
once. Creating the object loads no native engine or dictionaries.

```python
from transliterasi_jawa import Transliterator

reader = Transliterator(orthography="traditional")
written = reader.to_aksara("tulisan")   # ꦠꦸꦭꦶꦱꦤ꧀
reader.to_latin(written)               # tulisan
reader.to_jgst(written)                # tulisan

# Convert independent lines lazily, keeping each line's own word boundaries.
for text in reader.batch(["ꦲꦶꦏꦶꦲꦤ", "ꦲꦏꦸ"]):
    print(text)
```

| Setting | Default | Effect |
| --- | --- | --- |
| `orthography` | `"simplified"` | Choose `"traditional"` for Traditional spelling in both directions. |
| `normalize` | `True` | Set to `False` to supply PUJL directly, like `--no-normalize`. Writing still applies aksara spelling conventions and learned marks. |
| `segment` | `True` | Set to `False` to use the raw Latin and JGST readers, like `--no-segment`. |

Pass `paragraphs=True` to `reader.to_aksara(text)` to mark the start of each
line, matching the CLI default. The module-level `to_aksara` and `to_latin`
remain raw transforms. For example, `Transliterator().to_latin("ꦲꦶꦏꦶꦲꦤ")`
returns `"iki ana"` and the raw `to_latin("ꦲꦶꦏꦶꦲꦤ")` returns `"ikihana"`.

### Convert batches and streams

Use `batch` for independent strings and `stream` for arbitrary chunks of
decoded text. Both return lazy iterators. Set `target` to `"latin"` (the
default) or `"jgst"` to read aksara, or to `"aksara"` to write Latin text.
Only the writer accepts `paragraphs=True`.

```python
from transliterasi_jawa import Transliterator

engine = Transliterator()
assert list(engine.batch(["opo", "tulisan"], target="aksara")) == ["ꦲꦥ", "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀"]
chunks = ["ꦲꦶꦏꦶ", "ꦲꦤ\r", "\nꦲꦏꦸ"]
assert list(engine.stream(chunks)) == ["iki ana\r\n", "aku"]
```

Each stream result covers one logical line, including its original LF, CR or
CRLF if present. Splits inside a word, combining sequence or CRLF are safe.
Each line has its own context for historical spelling and segmentation.
Compare with converting each line separately. A single call on a whole
document can use evidence from other lines.

The stream buffers one incomplete line. To reject excessively long lines,
pass `max_line_chars` as a positive integer. It counts input Unicode code
points before normalization, excluding the line ending. Exceeding the limit
raises `ValueError` without splitting a word. Already yielded lines remain valid.

### Use a personal dictionary

Pass one or both mappings when creating a `Transliterator`. Each instance
takes a read-only snapshot, including for batch and stream conversions.

```python
from transliterasi_jawa import Transliterator

engine = Transliterator(spellings={"opo": "opo"}, readings={"ꦲꦤ": "Anna"})
assert engine.normalize_latin("opo") == "opo"  # preserve a regional spelling
assert engine.to_aksara("opo") == "ꦲꦺꦴꦥꦺꦴ"
assert engine.to_latin("ꦲꦶꦏꦶꦲꦤ") == "iki Anna"
```

- `spellings` maps a Latin word to its preferred PUJL spelling before
  writing. Matching is case-sensitive after NFC and soft hyphen removal.
  Hyphenated words are checked part by part. The preferred spelling wins
  over automatic normalization. Usual name pronunciation and aksara marks
  still apply when writing. With `normalize=False` this step is skipped.
- `readings` maps aksara to Latin. A complete run takes priority. Otherwise
  entries apply to words the segmenter can align with the reading. An
  entry inside a longer word cannot create a new space. Raw readers
  (`segment=False`) and letter-by-letter JGST ignore these preferences.
- Values use PUJL letters with optional internal apostrophes or hyphens.
  Case is preserved. Conflicting entries after NFC raise `ValueError`.

### Inspect decisions and source positions

`analyze_latin` explains the normalization step before writing.
`analyze_aksara` explains the PUJL reading. Their `text` matches
`normalize_latin` and `to_latin` respectively. For final aksara output use
`analyze_writing` with the same `paragraphs` option as `to_aksara`. For a
literal reading use `analyze_jgst`, which follows `to_jgst` and ignores
personal PUJL readings. Regular conversions skip building the list of spans.

```python
from transliterasi_jawa import Transliterator

result = Transliterator().analyze_aksara("ꦲꦶꦏꦶꦲꦤ")
for span in result.spans:
    original = result.source[span.source_start:span.source_end]
    reading = result.text[span.output_start:span.output_end]
    print(repr(original), repr(reading), span.reason)
# 'ꦲꦶꦏꦶ' 'iki' lexicon
# '' ' ' boundary
# 'ꦲꦤ' 'ana' lexicon
```

Ranges cover the original input and output in order, including punctuation.
They include the start and exclude the end. Python string indices count
Unicode code points. Use `result.ranges("utf-8")` for byte offsets or
`result.ranges("utf-16")` for UTF-16 code units, both without a byte order
mark. A word may cover several joined letters. If the reader cannot align
words reliably, the affected passage gets a single span.

For example, the writer can drop spaces and double a consonant at a suffix.
The source indices still refer to the original Latin text.

```python
engine = Transliterator()
written = engine.analyze_writing("opo tulisan")
assert written.text == "ꦲꦥꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀"
word = written.spans[-1]
assert written.source[word.source_start:word.source_end] == "tulisan"
assert written.text[word.output_start:word.output_end] == "ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀"
assert engine.analyze_jgst(written.text).text == engine.to_jgst(written.text)
```

These two methods check individual word conversions against the actual
whole-text result. Analysis costs extra transform calls. A context-dependent
spelling such as the initial vowel of a name can prevent an exact alignment.
In that case the method returns a single `transform` span for that line.
With segmentation disabled, JGST analysis uses entire aksara runs.

| Reason | Meaning |
| --- | --- |
| `override` | The caller supplied the spelling or reading, even if identical. |
| `letters`, `accents` | Normalization changed letters or only their marks. |
| `lexicon`, `spelling` | The segmenter's choice matches a dictionary entry or comes from other spelling recovery. |
| `writing`, `jgst` | A word mapped to aksara or JGST. Writing retains the reason for a preceding spelling change or override when applicable. |
| `boundary` | A word boundary was inserted, removed or hyphenated. |
| `paragraph` | The writer inserted a paragraph mark. |
| `transform` | A transform or fallback reading, including punctuation changes. |
| `unicode`, `unchanged` | Unicode cleanup alone or text preserved exactly. |

### Record the engine, rules and data versions

Save `version_info()` alongside a result to help reproduce it on another machine.

```python
import json
import transliterasi_jawa as jawa

print(json.dumps(jawa.version_info(), indent=2))
```

The report includes the installed distribution's `package_version`, selected
`backend`, and `engine_version` (the icu_experimental crate for ICU4X or
the linked ICU4C version for PyICU). It also reports `pyicu_version` when
applicable and `python_unicode_version`. Missing metadata or an unavailable
binding gives `None` for the corresponding version.

Three SHA-256 fingerprints cover the Python package sources (`code_sha256`),
Javanese XML files including a `CLDR_RBT` override (`rules_sha256`), and
linguistic TSV files plus `rw.txt` (`data_sha256`). They ignore checkout paths,
CRLF versus LF, generated SQLite files and caches. Save your orthography,
options and personal dictionaries separately. The report contains no text
you passed to the library.

The call reads files on disk and imports the selected binding when available.
It does not compile transforms or build a dictionary. Call it once per run
and restart the process after replacing rules or data so cached conversions
use the same files.

### Try native normalization

The experimental Rust normalizer uses the same default spelling policy as
`normalize`. Build a [packed dictionary](docs/packed-dictionary.md) from the
same revision as the installed package. Reuse one instance for many documents.

```python
from transliterasi_jawa.experimental import PackedNormalizer

normalize_fast = PackedNormalizer("/tmp/jawa.bin")
assert normalize_fast("dheweke lungo") == "dhèwèké lunga"
```

Use `PackedNormalizer(path, mmap=True)` only with a trusted, immutable local
file. Never edit or truncate the mapped file while an instance is alive.
The default copies the file and allows it to change after loading.

The dictionary is a separate file. A stale or corrupt build raises
`ValueError`. Keep using the Python API for personal spellings and analysis.
The normal package entry points and their lazy loading behavior are unchanged.

### Try native Latin segmentation

Use `PackedSegmenter` with the same [packed dictionary](docs/packed-dictionary.md).
Pass Latin text, including unspaced text read from aksara. Choose the
orthography of the original script when constructing the segmenter.

```python
from transliterasi_jawa.experimental import PackedSegmenter

simple = PackedSegmenter("/tmp/jawa.bin")
traditional = PackedSegmenter("/tmp/jawa.bin", traditional=True)
assert simple("akuarepmangansega") == "aku arep mangan sega"
assert simple("tulissan") == "tulisan"
assert traditional("tulissan") == "tulissan"
```

Reuse each instance across documents. The same immutable-file requirements
apply to `mmap=True`. Simplified mode uses the package's JGST defaults and
checks them against the current rules and word lists. The experimental
reader uses default scoring and only folds doubled consonants when the
accentless key is ASCII. For direct aksara input, keep using `transliterate`.

### Build a wheel with the precompiled aksara dictionary

For faster startup and lower memory use, build the dictionaries once in a
clean checkout with the bundled rules. Run these commands in a virtual
environment with the source build prerequisites above.

```sh
python -m pip install . build
python tools/build_jgst_defaults.py --check
python tools/build_aksara_dictionary.py
python -m build
```

The generator checks the Latin lexicon, normalization variants, learned JGST
spellings, hyphenation and both aksara word lists before replacing
`data/aksara.sqlite3`. Identical Simplified and Traditional entries share a
row. This local file goes into the source
distribution and wheel. It derives from the [same lexical data](#data)
and carries the same attribution requirements. For a smaller distribution,
build from a clean checkout without running the dictionary generator.

With stock ICU4X, normalization, segmentation and writing look up words
on demand in the read-only database. Latin-only operations still load no
transform engine. To compare the source tables, set
`TRANSLITERASI_JAWA_PRECOMPILED=0` before importing the package.
Changed inputs, older database formats, PyICU and Python builds without
SQLite also use the source tables. Only the generated aksara word lists
use a writable JSON cache when available. See the [measurements](ROADMAP.md#precompiled-dictionary-results)
for the size and speed trade-off.

## How it works

1. **Transform.** jv-Latn-t-jv-java reads Simplified spelling and jv-Latn-t-jv-java-m0-trad
   Traditional spelling (*Tata Tulis Aksara Jawa*, Kongres Aksara Jawa I, 2021). They are compiled
   with ICU4X from `vendor/cldr-rbt`. Both read U+200B as a word space.
2. **Segment** ([aksara_segment.py](src/transliterasi_jawa/aksara_segment.py)). The words are
   found in the aksara, before they are read. The lexicon is written in aksara by
   jv-Java-t-jv-latn, each word in its standard spelling: in Simplified spelling as it is, with a
   root's last consonant twice before a suffix as KAJ writes it (*ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀* tulisan; pp. 44-50),
   and without accents, as text without them is written (*ꦲꦁꦒꦮꦼ* nggawe); in Traditional
   spelling; and a name that starts with a vowel also with the aksara swara it takes after
   another word (*ꦆꦤ꧀ꦢꦺꦴꦤꦺꦱꦶꦪ*). Words written alike are one entry (*maos*, *mahos*: ꦩꦲꦺꦴꦱ꧀).
   Each run of aksara is read as the cheapest sequence of words, a word costing −log of its
   frequency and each space a little more, and a word starts only at a letter, never at a
   sandhangan or pangkon. A space is kept only where the cheapest reading without it costs
   clearly more (the *margin*), so a run that is one word, or could be, stays whole. A word is:
   - in the aksara lexicon: in Robson & Wibisono, or found at least 20 times in Wikimedia text
     and four letters long or more; one found only in Wikimedia text, mostly names, costs more;
   - as the transform reads it, a stem found at least 20 times with a prefix and up to two
     suffixes, which PUJL writes joined to it (*udané*, *sirahku*, *dipunarepaken*), or a word of
     the lexicon without letters the aksara must write and PUJL may not, as other writers'
     aksara have them: a ha between two vowels (*ꦩꦲꦺꦴꦱ꧀* maos), the glide after i or e, u or o
     before another vowel (*ꦢꦶꦪꦁꦒꦼꦥ꧀* dianggep, but *kuwi*, *piyé*), the ha before a nasal and
     a consonant at the start of a word (*ꦲꦁꦒꦮꦺ* nggawé, but *anggota*);
   - anything else, at a high cost for each letter, so that one unknown word does not stop the
     rest of its run from being split.

   U+200B goes between the words found (`breaks`), the transform reads the aksara with those
   word spaces, so that each word is read with its start (ha as a vowel, *ꦩꦔꦤ꧀ꦲꦠꦶ* *mangan
   ati*; a swara after a word as a capital) and its end, and each word it knows then takes its
   lexicon spelling: its é and è, its consonant once where Simplified writes it twice at a suffix
   (*ꦲꦺꦴꦩꦃꦲꦺ* omahé), and without a glide or ha that PUJL does not write (*ꦢꦶꦪꦫꦤꦶ* diarani).
   The ha most of KAJ's examples write after the k of -kaké and -kaken (*ꦲꦤ꧀ꦢꦢꦺꦏ꧀ꦲꦏꦺ* ndadékaké,
   pp. 70-71), where no mark closes the syllable after it, is read inside the word, and no word
   starts at it: *aké* and *aken* are no words of their own (*ꦲꦤꦏ꧀ꦲꦏꦺꦃ* stays *anak akèh*).
   Words too close to call stay together, each with its own letters. Two words that repeat, or
   that the lexicon hyphenates and whose consonants repeat, are joined with a hyphen
   (*anak-anak*, *bola-bali*, *pangarep-arep*). Other letters never change. The reader uses a
   precompiled aksara lexicon when available. Generating the fallback can take
   some time on first use. Its cache under `~/.cache/transliterasi-jawa` or
   `$XDG_CACHE_HOME/transliterasi-jawa` is keyed by the inputs.

   In mixed text, Latin labels are kept as written. For example, `Label ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀` reads
   `Label tulisan`. The two segmenters share the search for word boundaries. Each candidate
   contributes its cost to the boundaries it crosses, so the work per candidate is bounded by
   the maximum word length.

   Until December 2026 the words were found in the Latin reading instead, which the aksara say
   more about: a ha is a word's first letter or it is not (*ꦧꦸꦏꦸꦲꦶꦏꦶ* is *buku iki*; read as
   *bukuhiki*, it might be *bukuh iki*), and a consonant written twice is a suffix's or two
   words' (see Measurements). That segmenter ([segment.py](src/transliterasi_jawa/segment.py):
   `segment`, `--latin`) still splits Latin text that is PUJL already, the same way over letters,
   and the aksara segmenter takes its stems, affixes and letters from it.
   **JGST** ([jgst.py](src/transliterasi_jawa/jgst.py); `--jgst`, `transliterate_jgst`): the
   aksara read letter for letter, with every letter they write (the ha of a word that starts
   with a vowel, glides, consonants twice, cecak ŋ apart from nga ṅ), and the segmenter's spaces
   and hyphens carried over from the PUJL reading at the same letters: *ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ*
   *haku haṛp maṅan sěga*. A space falls only where the letters on both sides match, before a
   word's ha, before the a the aksara write before a nasal and a consonant (*haŋgawé*), and
   after a pangkon read as a comma (*saṅět/ pak*). JGST to aksara ignores spaces, so they lose
   nothing.
3. **Taling** ([taling.py](src/transliterasi_jawa/taling.py)). The aksara write é and è alike.
   Each word found, split off or not, takes the é and è of its standard spelling (*kabupatén* →
   *kabupatèn*), and an unknown word made of a known root and affixes the root's (*dipundékék*
   → *dipundèkèk*; a root's final é is è before -ni, -kaké, -kaken: *duwèni*). Other letters
   never change. See Measurements.

## Latin to aksara

The aksara need the standard spelling: PUJL *e* is pepet (ꦼ) and *é*, *è* taling (ꦺ), and *a* and
*o* are different letters. People write Javanese in Latin otherwise: final *a* as it is said, *o*
(*opo*, *lungo*, *konco*); *e* for every e (*dheweke*); the pre-1972 spelling (*djaman*, *tjara*,
*tahoen*); *ê ĕ* for pepet and *å* for a. The normalizer
([normalize.py](src/transliterasi_jawa/normalize.py)) looks each word up by its letters alone and
weighs the spellings the sources give it:

- **Letters.** Final *o* is tried as *a* (and an *o* before it: *konco* → *kanca*), and the old
  spelling in its new one (*dj* as *j* or *dy*, *tj* as *c* or *ty*, *oe* as *u*, *j* as *y*). A
  word is respelled only if it is rare beside the respelling (20 times rarer), and only if no
  other respelling comes near (*bolo* could be *bola* or *bala*): *sego* → *sega*, but *loro*
  stays, since *lara* and *loro* are both common words. A capitalized word is respelled only into
  a word of Robson & Wibisono's: *Djawa* → *Jawa*, but *Soekarno* stays. A word with a suffix is
  spelled as its stem and the suffix: *koncone* → *kancané*. A capitalized word ending in *o*
  needs evidence for the whole word before that *o* is read as a suffix (*Wilfredo* stays).
  Old spelling is interpreted once, so *wadja* stays as written when *waja* and *wadya* compete.
- **Accents.** The letters then take the accents of the commonest spelling in Wikipedia, which
  writes them (Leipzig's text does not): *dheweke* → *dhèwèké*, *seneng* stays *seneng*, unless
  the plain spelling is over three times commoner, which a pepet word's is. Accents the writer
  gave are kept where Wikimedia text writes that spelling three times or more, or Robson &
  Wibisono list it: the sources give accents to a word that has none, not new ones to a word that
  has them (*akéh* stays, though *akèh* is commoner; so do *gèdhèg* and *biasané*). On a word
  neither Robson & Wibisono nor its root's entry has, a loan, the writer's é and è are kept
  where the sources only lack them (*néutron*, which they write *neutron*); where the dictionary
  has the word, its pepet stands (*disébabaké* → *disebabaké*). Where two spellings have no
  counts at all, the word stays as written (*dhedher* and *dhèdhèr* are both Robson & Wibisono's).
- **Anything else** stays as written, with *ê ĕ ə* as *e* and *å* as *a*.

`python tools/evaluate_normalize.py` spells the held-out Wikipedia sentences the ways people
write, normalizes them, and compares:

| Spelled with | Words respelled | Restored | Left as spelled | Other accents | Other letters |
|---|---:|---:|---:|---:|---:|
| e for é, è | 2,283 | 86% | 10% | 4.0% | 0.2% |
| that, and final -o | 5,745 | 88% | 9% | 2.4% | 0.4% |
| e for é, è, and the old spelling | 9,247 | 85% | 11% | 4.1% | 0.1% |

*Other accents* are mostly where the dictionary and Wikipedia disagree (*akéh*, *akèh*). Of the
words the spelling left alone, the normalizer gives 4–5% accents the sentence did not write
(*dening* → *déning*, *liyane* → *liyané*: Wikipedia writes both) and 0.1–0.2% other letters, most
of them corrections of the sentence's own spelling (*sego* → *sega*, *Toemoeli* → *Tumuli*).

Normalized as they are written, the sentences' 21,486 words are left as they are (95.8%), given
accents where they have none (3.9%), given other accents (0.1%: spellings the sources write fewer
than three times, mostly corrections, *Bélanda* → *Belanda*, *céndérung* → *cenderung*) or other
letters (0.2%).

### Murda, mahaprana and swara

PUJL writes *Pakubuwana* as it writes *pakulitan* and *Islam* as it writes *iku*, but aksara
texts write ꦦꦑꦸꦨꦸꦮꦟ with murda and ꦆꦱ꧀ꦭꦩ꧀ with swara, where *iku* has ha (ꦲꦶꦏꦸ). No rule
can know which words take them; the texts can.
[tools/aksara_spellings.py](tools/aksara_spellings.py) reads the aksara of Javanese Wikisource
(transcribed books of the 19th and early 20th centuries, and a Bible) and Wikipedia into JGST,
the letter-for-letter Latin, splits it into words with the segmenter, and keeps each word's
spellings: `katantra/words/jv/aksara.tsv`. [annotate.py](src/transliterasi_jawa/annotate.py) then gives a word
the marks its texts mostly give it:

- in **Traditional** spelling, murda and mahaprana letters (ꦑ ꦓ ꦖ ꦙ ꦟ ꦜ ꦞ ꦦ ꦨ ꦯ ꦰ ꦘ), long
  vowels and swara; in **Simplified**, their swara only (its murda is another matter, below);
- only where the spelling is the rules' but for marks, cecak inside a word and doubling aside
  (old books write both), and where the mark is the majority's (two thirds for swara, since
  native words take ha, and three quarters for a swara at the start of one of Robson &
  Wibisono's words or a word derived from one of their roots: the texts write *urang* with swara
  7 times in 10, and it keeps ha, as KAJ's *urang ayu* has it): *Pakubuwana*, *Surakarta*, *Sinuhun*, *Semar*, *Ramayana*
  (ā), *Islam*, *Inggris*, *April*;
- only adding: a letter the rules choose (ꦟ in *kanthil*) stays.

A word that starts with a vowel and that the texts do not settle takes swara there when it is
not Javanese, by the same reasoning as below: not one of Robson & Wibisono's words, nor a derived
word of one of their roots (*a-klambi*, *a-pa-parab*, *ing-usada-nan*), nor a word the affix
rules know. Loans and names then have KAJ's swara (printed pp. 60-61: *akuarium* ꦄꦏꦸꦮꦫꦶꦪꦸꦩ꧀,
*éugénol* ꦌꦈꦒꦺꦤꦺꦴꦭ꧀; *alfamart* ꦄꦭ꧀ꦥ꦳ꦩꦂꦠ꧀), and Javanese words keep ha (*iku* ꦲꦶꦏꦸ, *opak*
ꦲꦺꦴꦥꦏ꧀). A word written with e keeps ha: a pepet has no swara, and a loan's e is mostly an è
written without its accent (*email*). With the three-quarters bar above, of the KAJ examples these
rules change they get eight right and none wrong (*éugénol*, *èkspor*, *alfamart*, *urang ayu*…); against the pages, 54 more
occurrences in Simplified and 46 in Traditional are written as the pages write them.
`python tools/swara_candidates.py` lists every word written with a swara at its start, and why,
and the dictionary words the texts' swara does not reach by three quarters, for review; the
owner's corrections go in `katantra/words/jv/marks_override.tsv` (the word, then `-` for none; not made yet:
create it with the first correction, and give it an entry in `lists.json`).

A vowel after a is written three ways ([hiatus.py](src/transliterasi_jawa/hiatus.py), KAJ
pp. 73-76): ha in Javanese words (*mau* ꦩꦲꦸ, *saiki*), swara in loans and names (*maaf* ꦩꦄꦥ꦳꧀,
*bait* ꦧꦆꦠ꧀), and dirga mure for ai and au said as one syllable (*santai* ꦱꦤ꧀ꦠꦻ, *taulan*
ꦠꦻꦴꦭꦤ꧀). Javanese words are a closed class and loans and names an open one (the owner's
reasoning), so ha goes to the words on a list and swara or dirga mure to the rest. The list, first
to last: the owner's decisions (`katantra/words/jv/hiatus.tsv`); the aksara texts, for a word they write twice
or more (a name they write with ha keeps it in both systems, the owner's choice: *Israél*
ꦆꦱꦿꦲꦺꦭ꧀); Robson & Wibisono's words; and a derived word's root, with ha where an affix meets it
(*ka-anggep* ꦏꦲꦁꦒꦼꦥ꧀). Dirga mure follows the Indonesian syllable rule: ai and au at the end of a
word or before a consonant and a vowel. At the start of a word, ai and au are the swara ꦍ and
ꦎꦴ by the same rules (KAJ p. 7: *Airlangga* ꦍꦂꦭꦁꦒ, *aurat* ꦎꦴꦫꦠ꧀, after a pangkon its pasangan:
*tutup aurat* ꦠꦸꦠꦸꦥ꧀ꦎꦴꦫꦠ꧀); a word on the list keeps ha (*aub*). A long vowel written twice at
the start of a word, lowercase, is the swara dirga (*aakara* ꦄꦴꦏꦫ, *iiswara* ꦇꦱ꧀ꦮꦫ: the
transforms); a capitalized one is a name of two syllables (*Aan*). After a syllable that has the
ya or wa glide already, -a takes ha in both systems, the root known or not (KAJ p. 105: *tawua*
ꦠꦮꦸꦲ, *nyuwowoa*; *mlebua* ꦩ꧀ꦭꦼꦧꦸꦮ has the glide). Reading aksara, the segmenter keeps a swara inside the word
it is in: one in a word it knows, or after a vowel where it knows no word (a space would as likely
be false: *maérah*), and starts a word at one after pangkon, cecak, layar or wignyan (*kèn Arok*).

Ta and da mahaprana (ꦡ ꦣ) are not learned: the texts write them for tha and dha (ꦛ ꦝ, PUJL th
dh) as a variant (*dhateng* with ꦣ 387 times, with ꦝ 2,529). Names keep their spelling in Latin
and are written in aksara as they are said: the old spelling (*Soekarno* ꦱꦸꦏꦂꦤ), and -o for the
[ɔ] that PUJL writes a. The first of these that speaks for a name decides:

1. the owner's names, `katantra/words/jv/names.tsv`: the name as written, then as said (*Tjokroaminoto*
   *Cakraaminata*, as Javanese Wikipedia's article writes it, ꦕꦏꦿꦲꦩꦶꦤꦠ);
2. the aksara texts, where they write the name with a, in the last syllables or all of them, at
   least ten times as often as with o (*Prabowo* ꦥꦿꦧꦮ, *Joko Widodo* ꦗꦏꦮꦶꦢꦢ, *Wonosobo* ꦮꦤꦱꦧ);
3. Javanese Wikipedia, `katantra/words/jv/names_wikipedia.tsv`: 796 names, mostly of villages, whose
   Indonesian spelling redirects to a PUJL title (*Banjarejo* → *Banjareja*, *Cokroyasan* →
   *Cakrayasan*) or whose lead gives them in aksara (*Ganjar Pranowo*: *Pranawa*). Where the aksara
   texts write these names, they write the a (151 names) and not the o (2: *Slendro*, *Trowulan*,
   left out); Wikipedia's a before a consonant cluster (*Gondo*: *Ganda*) loses to the texts'
   (*gonda* 17 times, *ganda* 10). Names it spells two ways (*Bojonegoro*) and words Robson &
   Wibisono list with o (*Semono*) are left out too ([tools/wikipedia_names.py](tools/wikipedia_names.py));
4. Latin text, as for the aksara texts but at least 30 times;
5. element by element (*karto*, *su* + *wiryo*), if each element's a is attested as in 2 or 4
   and the element is found in at least one other of the lexicon's names in -o (*Kartosuwiryo*
   ꦏꦂꦠꦱꦸꦮꦶꦂꦪ, *Diponegoro* ꦢꦶꦥꦤꦼꦒꦫ, *Sidoarjo*). This follows Uhlenbeck (1969: 332): a man's
   adult name is two components, both nearly always ending in -a, from a stock of about 200; a
   second component of two vowels takes di-, wi- or su- (*Wongsodikromo*: *Wangsadikrama*); and
   the exceptions are first components *Adi-* and *Mangun-* and second component *-ningrat*
   (*Adinegoro*: *Adinegara*, *Suryoningrat*: *Suryaningrat*). He also finds that "e and o hardly
   ever occur in Javanese non-motivated names" (p. 335): a Javanese name's o is [ɔ]. Of the
   lexicon's names, 108 are read so, all Javanese, and where the aksara texts write one they
   write the a. A Javanese word in a foreign name by chance (*cino* in *Mendocino*, *coro* in
   *Coronado*) and a reduplication (*gadogado*) are left as written.

Against Javanese Wikipedia's list, 2, 4 and 5 alone give 182 names as it does, leave 603 as
written and give 7 other letters, all the o before a cluster as in *Gondo*. Latin counts alone
read *Tobo* as *Toba*, for Lake Toba; Wikipedia's *Taba* comes first.

The spelling builder holds out one page in eight. It assigns the whole page before splitting
long pages among workers. The checked-in table and the page scores below predate this change.
Chunks of a long page could previously appear on both sides of the split.

In that evaluation (`python tools/evaluate_annotate.py <held-out file>`),
97.9% of words are given the marks their page has or, mostly, none where it has none;
0.33% are given marks their page does not have, mostly words the texts spell both ways (*Islam*
with ha on some pages, *Pakubuwana* with and without murda). Of the words given marks, the page
has them on 88%; of the marks on the pages, 58% are given.

`python tools/list_marks.py` lists every word given marks, with how many texts give it these
marks, none or another spelling, for review by eye. The owner's decisions go in
`katantra/words/jv/marks_override.tsv` (word, then the JGST to use, or `-` for none) and come before what the
texts say.

**Murda for names.** KAJ (pp. 4-5) allows murda, in Simplified too, for the name of God and of
people, places and things held in honour, and on the first letter only for an ordinary person's
name; it is never required. Which name is which is the owner's call, in `katantra/words/jv/murda.tsv` (not made yet, like
`marks_override.tsv`): a word, then `revered` or `name`. annotate.py puts the transforms' marks before such a word when it is
capitalized (ʺ revered, ʹ name; *budi* "mind" is not *Budi*): *Sinuhun Pakubuwana* with
*Pakubuwana* revered is ꦱꦶꦤꦸꦲꦸꦤ꧀ꦦꦑꦸꦨꦸꦮꦟ in Simplified. In Traditional, the texts' marks for a word
come first, and the owner's murda applies where they give none.

### Where a suffix meets its root

Simplified aksara show where a derived word's root ends (KAJ pp. 39-51); PUJL and Traditional
aksara do not (p. 124). A root's last consonant is written twice before a suffix that starts with
a vowel (*tulisan* ꦠꦸꦭꦶꦱ꧀ꦱꦤ꧀, *omahé* ꦲꦺꦴꦩꦃꦲꦺ), and so is the n of -an before another suffix
(*gambarané* ꦒꦩ꧀ꦧꦂꦫꦤ꧀ꦤꦺ); -a after a vowel takes ha where no glide joins them (*bisaa* ꦧꦶꦱꦲ,
*priyayia* ꦥꦿꦶꦪꦪꦶꦲ); after a vowel and with a prefix or infix, -i is -nni (*nglakoni* ꦔ꧀ꦭꦏꦺꦴꦤ꧀ꦤꦶ)
and -an -nnan (*tinampanan* ꦠꦶꦤꦩ꧀ꦥꦤ꧀ꦤꦤ꧀), -ana after a vowel -nnana but once with dak- and ko-
(*tambanana* ꦠꦩ꧀ꦧꦤ꧀ꦤꦤ, *dakcritanana* ꦢꦏ꧀ꦕꦿꦶꦠꦤꦤ), and -aké after a vowel -kkaké (*nglintokaken*
ꦔ꧀ꦭꦶꦤ꧀ꦠꦺꦴꦏ꧀ꦏꦏꦼꦤ꧀; see below); ka- joins a root's first vowel (*kapiken* ꦏꦥꦶꦏ꧀ꦏꦼꦤ꧀, *késuken*) and
is ku- before w (*kuwajiban* ꦏꦸꦮꦗꦶꦧ꧀ꦧꦤ꧀); the -an of ka-…-an takes a root's last a, and a suffix after it doubles the n as after any closed root (*kambanen* ꦏꦩ꧀ꦧꦤ꧀ꦤꦼꦤ꧀ from *amba*, *kabangsané* ꦏꦧꦁꦱꦤ꧀ꦤꦺ from *bangsa*; where the ka-…-an word is Robson & Wibisono's or Wikimedia text writes it 5 times or more, and not before -a alone: *kalaksana*); sa- is also written as said, se- and sak- (*sedurungé*, *sakdurungé* ꦱꦏ꧀ꦢꦸꦫꦸꦁꦔꦺ); a root that starts with uw may lose its u before -é or -ipun where the short form is a word of Robson & Wibisono's that Wikimedia text writes 20 times or more (*sawisé* ꦱꦮꦶꦱ꧀ꦱꦺ from *uwis*, *wongé* ꦮꦺꦴꦁꦔꦺ; not *kawasan*, *wangi*); a pepet may go unsaid, a root's after a prefix (*katrangan* ꦏꦠꦿꦁꦔꦤ꧀ from *terang*) or a prefix's before r or l (*slawasé*, *plataran*), where the full form is a word of Robson & Wibisono's or Wikimedia text writes it 5 times or more (*katerangan*, *selawasé*, *palataran*); the nasal prefix may follow pa- or pe- before -an or -en (*pangadilan* ꦥꦔꦢꦶꦭ꧀ꦭꦤ꧀, *pembangunan* ꦥꦼꦩ꧀ꦧꦔꦸꦤ꧀ꦤꦤ꧀); a root's first consonant and pepet before it (dwipurwa) are a prefix (*bebarengan* ꦧꦼꦧꦉꦁꦔꦤ꧀, *wewatesané*), but not m, n, ny or ng, which is more often a nasal prefix (*memiringi*), nor where a shorter stem of the word is a word Wikimedia text writes 20 times or more (*tetepaken*, not *te-tepak-en*); pi- keeps a root's ha (*piala* ꦥꦶꦲꦭ). [andhahan.py](src/transliterasi_jawa/andhahan.py) writes these letters
into the Latin before jv-Java-t-jv-latn makes the aksara, where:

- the word is a prefix, a root of Robson & Wibisono's (two syllables or more, written 20 times
  or more in Wikimedia text; before -aké, -aken and -ipun, which are never part of a root, any
  of theirs that Wikimedia text writes, *nyoplokaké*) and suffixes, and not capitalized
  (*Bangkalan* is a name); a bare -a or -i on a consonant is not taken off a word Robson &
  Wibisono have whole (*antara*, not *antar-a*), nor -a after what looks like a prefix (*kalima*,
  *kusuma*), but -i after a prefix, a nasal or an infix is (*miwiti* ꦩꦶꦮꦶꦠ꧀ꦠꦶ, though they list it), nor -né after a vowel doubled (*regané*, p. 45),
  unless only the longer is a root (*sabun-é* ꦱꦧꦸꦤ꧀ꦤꦺ, p. 32) or, where both are, the longer is the
  commoner word in Wikimedia text (*sa-jero-né*, *kekaroné*, but *mudun-é* ꦩꦸꦢꦸꦤ꧀ꦤꦺ, *pamangan-é*); ka- is not joined to a word
  Wikimedia text writes 20 times or more that Robson & Wibisono do not have (*kawasan*, a loan,
  not *ka-awas-an*);
- or, for a word the rules cannot take apart, the aksara texts write the letter in a third of
  their spellings or more, after a known word of two syllables or more (*dhèwèké* ꦝꦺꦮꦺꦏ꧀ꦏꦺ);
- and, for a lone -a or -i after no prefix or a nasal one, where the rules' parse is weakest,
  not where the texts write the word 10 times or more and never so (*kayata*, *karasa*, *materi*:
  words of their own, not *kayat-a*); elsewhere KAJ's rule stands whatever the texts do, which
  have their typos and habits (*kecamatan* ꦏꦼꦕꦩꦠ꧀ꦠꦤ꧀, *ditepungi*, *katresnané*; the owner's choice,
  December 2026). The texts cannot rule out the n of -i after a prefix either, which the rules write whether the root ends in a vowel or
  in n (*di-tampa-ni*, *di-tampan-i*: ꦢꦶꦠꦩ꧀ꦥꦤ꧀ꦤꦶ, KAJ p. 46), so that the texts' spelling says
  nothing of the root; a root that is itself a nasal form counts as prefixed (*nampa*:
  *nampanni*).

The texts alone cannot decide: many of them double nothing (*ukuran*: 9 doubled, 28 not), so
that most do not is no sign. The rules change 1,709 of the 26,857 words of the evaluation
sentences (798 different words); of 100 of these drawn at random, about 98 are right by KAJ's
rules, and the rest take a root that is not one (*usaha* as *usah-a*). The rules for -an, -i and
-aké after a vowel, ka- and ku-, and rare roots before -aké (December 2026) change 203 more
(111 different words: *digunakkaké*, *nguwasanni*, *jamanné*, *kadohhan*), all right by them as
far as we can tell; letting the rules write the n of -i after a prefix where the texts never do
changes 20 more (7 words: *ngenanni*, *nduwènni*, *nekanni*).

`python tools/root_misses.py [--show N] [--kind KIND]` measures how well the rules find roots:
of the words the aksara texts write with a consonant doubled before a suffix, which the rules
double too, and the misses by kind (some, such as the n of -né after a vowel, KAJ does not
double); and the words the rules double where the texts never do. Taking the dwipurwa as a prefix
(December 2026) brought the reduplicated misses from 24 words to 6, and the words the rules double
where the texts never do from 39 to 41 (*wewangunan*, *sesampunipun*).
Taking -i off a verb with a prefix that Robson & Wibisono list whole (*miwiti*, *ngalami*,
*ngliwati*) brought the rules into agreement with the texts on 85 more words (13,600
occurrences), with none more where the texts never double; it changes 375 words of Wikimedia
text, a few of them wrongly (*ngabehi*, a title; *milisi*, a loan). With -a it would be wrong
every time (*kalima*, *karana*, *kusuma*).
The nasal prefix after pa- or pe- before -an (*pangadilan*, *pengalaman*) brought 18 more words
into agreement (2,900 occurrences) and changes 485 words of Wikimedia text; the rules would now
double two that the texts never do (*pendhidhikan*, *pananggalan*).
se-, sak- and the u of *uwis* (*sawisé*, *sakdurungé*, *wongé*) brought 13 more words into
agreement (11,900 occurrences: *sawisé* alone is 9,500) and change 185 words of Wikimedia text,
a few wrongly (*selapura*, a name; *seketika*, a loan); the rules would double two more the texts
never do (*sakjerone*, *saktekane*). Keeping the texts' veto only for a lone -a or -i, and taking
-né after a vowel where its root is the commoner word, changes 79 words of Wikimedia text
(11,000 occurrences): *kecamattan*, *pendhidhikkan*, *ditepungngi* now as KAJ writes them, and
*saliyané*, *sajabané*, *kekaroné*, *sakjeroné* with the n once; the words the rules double where
the texts never do are now 14, the n of -ni after a prefix and the -an words above.
A pepet unsaid (*katrangan*, *paprangan*, *plabuhan*, *ditrapaké*, *slawasé*) brought 4 more words
into agreement and changes 31 words of Wikimedia text (3,000 occurrences), all right as far as
we can tell but *katriṇi*.


## Data

The word lists are [Katantra](https://github.com/iwsfutcmd/katantra)'s `words/jv/`, read from the submodule `katantra/`, where they
are kept with what else is known of Javanese; `katantra/words/jv/lists.json` gives each one's columns, sources and licence. `data/` has what is derived
from them.

- `katantra/words/jv/rw.txt`: the Javanese words of Stuart Robson and Singgih Wibisono, *Javanese English
  Dictionary* (Periplus, 2002): the words of its headwords, derived forms and set phrases, each
  once, sorted, with nothing else from the book (no glosses, labels, phrases or examples). Made by
  [tools/rw_words.py](tools/rw_words.py) from the EPUB.
- `katantra/words/jv/wikimedia.tsv`: word counts from the Javanese Wikipedia, Wikisource and Wiktionary (dumps
  of December 2026), every word seen twice or more, in the articles and lines that pass the
  spelling checks below. One article in 16 is held out of the counts.
  Made by [tools/count_wikimedia.py](tools/count_wikimedia.py). From text under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), by the contributors to those
  projects; shared under the same licence.
- `katantra/words/jv/leipzig.tsv`: word counts from the Javanese web corpora of the
  [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/en/download/Javanese)
  (jav-id_web_2013_30K and jav-id_web_2015_30K), every word seen twice or more, from the
  sentences that pass the spelling checks below; one in 16 is held out. Made by
  [tools/count_leipzig.py](tools/count_leipzig.py). The corpora are under CC BY (D. Goldhahn,
  T. Eckart and U. Quasthoff, "Building Large Monolingual Dictionaries at the Leipzig Corpora
  Collection: From 100 to 200 Languages", LREC 2012); so are these counts.
- `data/lexicon.tsv`: all three together, without the English glosses that the EPUB sets in bold
  by mistake ([tools/build_lexicon.py](tools/build_lexicon.py)). This is what the segmenter
  reads.
- `katantra/words/jv/aksara.tsv`: how the aksara of Javanese Wikisource and Wikipedia spell 18,000 words, in
  JGST, from the pages not held out ([tools/aksara_spellings.py](tools/aksara_spellings.py)).
  CC BY-SA 4.0, as above.
- `data/jgst_defaults.tsv` lists the keys in `aksara.tsv` whose default JGST spelling folds
  to different letters. It shares the Wikimedia attribution and CC BY-SA 4.0 licence above.
  Run `python tools/build_jgst_defaults.py` after updating the counts or the PUJL to JGST
  rules. Use `--check` to verify the table. If either input differs, the library calculates
  the defaults with the selected transform engine.
- `katantra/words/jv/names_wikipedia.tsv`: 796 names as Javanese Wikipedia spells them where Latin writes o for
  a, from its redirects and leads ([tools/wikipedia_names.py](tools/wikipedia_names.py)).
  CC BY-SA 4.0, as above.
- `katantra/words/jv/names.tsv`: the owner's names, as written and as said.
- `data/eval/review.txt`: 156 sentences written for a review of the cldr-rbt transforms.
- `data/eval/wikipedia.txt`: 2,000 Javanese sentences from the held-out Wikipedia articles
  ([tools/sample_heldout.py](tools/sample_heldout.py)); CC BY-SA 4.0, as above.

### Spelling of the sources

Sources other than Robson & Wibisono do not all write standard PUJL, and a second spelling of a
common word would be counted as a word of its own: *opo* beside *apa*. Every text is checked
([tools/orthography.py](tools/orthography.py)) before its words are counted, and left out for:

- **final -o**: an open *a* written as it is said (*opo*, *lungo*, *konco* for *apa*, *lunga*,
  *kanca*), checked on pairs whose -o form is no standard word (so not *loro* "two", *ngono*
  "like that");
- **the pre-1972 spelling**: *dj*, *tj*, *oe* where the word respelled is in Robson & Wibisono
  (*djawa*, *tahoen*), not in names that keep it (*Soekarno*);
- **another language**: a line of a Wikimedia article with more Indonesian or English function
  words than Javanese ones (a quotation, a list of references); a web sentence needs Javanese
  function words and no Indonesian ones.

A Wikimedia article is left out whole for its spelling, and so is a Leipzig website whose
sentences together write final -o or the old spelling; one word is no evidence there, since it
may be a name (the village of Soko, Raden Adjeng).
The accents are not checked: Wikipedia writes *é* and *è* in about four words in five that have
them, Leipzig's web text in one in ten, and the lexicon folds them anyway.

| Source | Texts | final -o | old spelling | Indonesian | accents | Left out |
|---|---|---:|---:|---:|---:|---|
| Javanese Wikipedia | 76,310 articles | 0.8% | 0.02% | 1.5% | 77% | 81 articles for final -o, 209 for old spelling |
| Javanese Wikisource | 1,857 texts | 0.0% | 3.5% | 3.3% | 86% | 1 for final -o, 32 for old spelling |
| Javanese Wiktionary | 67,572 entries | 0.0% | 0.00% | 0.1% | 97% | none |
| Leipzig web 2013 | 29,999 sentences | 0.3% | 0.02% | 22% | 4% | 44% (mostly Indonesian, or too short to tell) |
| Leipzig web 2015 | 29,995 sentences | 0.6% | 0.02% | 48% | 10% | 67% (likewise) |

*final -o*: share of the pairs' words written with -o; *old spelling*: share of all words;
*Indonesian*: Indonesian function words against Javanese ones; *accents*: share of common words
with é or è (*dhèwèké*, *kabèh*) that are written with them. Rates are from the held-out articles
(one in 16) for Wikimedia, and from every sentence for Leipzig. Of the Leipzig sentences, 25,204
are counted and 1,620 held out, mostly literary prose from the magazine Panjebar Semangat, in standard
spelling without accents.

To check a new source: `python tools/orthography.py report <name>=<file>` (`<name>:strict=` for
web text).

## Measurements

The [ICU4X plan](docs/icu4x-plan.md) records the portability decision, backend timings,
and the rule index experiment for future work.

`python tools/evaluate.py` writes each sentence in aksara, reads it back, and compares the word
boundaries with the sentence's own spaces, in the sentences that come back from the segmenter
with their own letters. *Found* is the share of its boundaries that come back; *false* counts
spaces put inside a word.

| | Spelling | Boundaries | Transform alone: found, false | With the segmenter: found, false |
|---|---|---:|---|---|
| Review sentences | Simplified | 518 | 21%, 1 | 88%, 1 |
| | Traditional | 521 | 38%, 3 | 90%, 1 |
| | Simplified, KAJ | 510 | | 89%, 1 |
| Wikipedia, held out | Simplified | 18,061 | 12%, 31 | 87%, 104 |
| | Traditional | 19,755 | 35%, 159 | 89%, 131 |
| | Simplified, KAJ | 16,606 | | 88%, 94 |
| JGST, Wikipedia | Simplified | 18,061 | | 87%, 110 |
| | Traditional | 19,755 | | 89%, 150 |
| Leipzig web, held out | Simplified | 12,803 | 13%, 23 | 87%, 75 |
| | Traditional | 13,458 | 34%, 127 | 88%, 92 |

The additional *all sentences, aligned* score includes sentences whose letters changed.
It aligns the reading to the original letters and credits each boundary at most once.
On all 2,000 Wikipedia sentences, Simplified finds 20,123 of 23,731 boundaries (84.8%)
with 154 false spaces. Traditional finds 20,699 (87.2%) with 173 false spaces.

*Letters* counts the sentences that come back with their own letters (case, accents and h set
aside):

| | Spelling | Sentences | From the transform | From the segmenter | Letters the transform had right, changed |
|---|---|---:|---:|---:|---:|
| Review sentences | Simplified | 156 | 132 | 154 | 1 |
| | Traditional | 156 | 135 | 155 | 0 |
| Wikipedia, held out | Simplified | 2,000 | 990 | 1,571 | 16 |
| | Traditional | 2,000 | 1,067 | 1,696 | 13 |
| Leipzig web, held out | Simplified | 1,301 | 743 | 1,042 | 37 |
| | Traditional | 1,301 | 770 | 1,090 | 35 |

Until the segmenter left out letters the aksara write and PUJL may not, only the sentences that
came back with their letters from the transform were measured, half of Wikipedia's (10,610
Simplified boundaries, 79% found, 60 false; Traditional 11,395, 81%, 86). Of the letters changed, most are a spelling that varies, given the more common
one (*kegiyatan* → *kegiatan*, *anggadhahi* → *nggadhahi*), and some two words that meet at a
consonant written twice and could be a root and suffix (*botol lan* → *botolan*). Of the
sentences still skipped, nearly all have a word the lexicon does not know with a glide or a
vowel the aksara write: names and foreign words (*Kerdos*, *radioaktif*) and abbreviations
(*DPRD*).

The Leipzig sentences are not in this repository: `tools/count_leipzig.py --held` writes them,
and `python tools/evaluate.py <file>` measures them. Adding the Leipzig counts to the lexicon
took these from 75% and 78% to 76% and 80%, with no more false spaces; the other figures moved by
one boundary in a hundred or less.

The costs (`Settings` in segment.py) of the Latin segmenter were tuned on the even lines of the Wikipedia sentences,
for as many boundaries as possible with no more false spaces than before (December 2026); the odd
lines and the Leipzig sentences check them. Two changes came first. A ha between vowels where two
words meet may go with either word, and the segmenter had counted a reading that put the space on
its other side (*bukuh iki* for *buku iki*) as one without it, and kept the words together; and a
word repeated with an affix is now hyphenated (*adep-adepan*, *kasendat-sendat*), as PUJL writes
it, where the two halves had been taken for two words. Then the margin went from 10 to 9 and the
cost of a space from 2 to 1. Before and after:

| | Spelling | Found, false: before | after |
|---|---|---|---|
| Wikipedia, even lines (tuning) | Simplified | 80.4%, 53 | 85.7%, 56 |
| | Traditional | 83.2%, 81 | 87.4%, 80 |
| Wikipedia, odd lines | Simplified | 80.9%, 40 | 86.2%, 50 |
| | Traditional | 83.5%, 63 | 87.8%, 74 |
| Leipzig web | Simplified | 77.1%, 75 | 82.9%, 72 |
| | Traditional | 80.7%, 113 | 85.5%, 103 |

Lower margins find more (margin 6: 91% on the even lines) at about one false space for every
twelve to fourteen boundaries more. Most of the false spaces left are in place names that Wikipedia writes as
one word (*Sumbermulya*, *Kedungmalang*), names and foreign words (*Handy Smurf*, *tentojouna*),
and where Wikipedia leaves out a space itself (*inggedong*), which the segmenter puts back and the
measure counts as false. Of the letters changed, the new ones are glide spellings given the
more common one as before (*biyasané* → *biasané*, *ruwang* → *ruang*), now that those words are
split off, and two more roots and suffixes (*bagel lan* → *bagelan*, *usul lan* → *usulan*).

Then the search moved from the Latin reading into the aksara (`aksara_segment.py`, December
2026), with the margin at 8, tuned on the even lines in the same way. The words it finds are known
by their aksara, so more sentences come back with their letters (Wikipedia 1,571 and 1,692 of
2,000, from 1,483 and 1,599), and the boundaries are counted in more of them. Latin segmenter
(above, after), and aksara:

| | Spelling | Found, false: Latin | aksara |
|---|---|---|---|
| Wikipedia, even lines (tuning) | Simplified | 85.7%, 56 | 86.8%, 54 |
| | Traditional | 87.4%, 80 | 88.0%, 69 |
| Wikipedia, odd lines | Simplified | 86.2%, 50 | 87.5%, 49 |
| | Traditional | 87.8%, 74 | 89.0%, 62 |
| Leipzig web | Simplified | 82.9%, 72 | 86.6%, 75 |
| | Traditional | 85.5%, 103 | 87.7%, 92 |

Both write their own aksara and read them, so the lexicon in aksara matches every word written
the same way. On aksara written by Benny Lin's transliterator, read without the U+200B its writer
puts between words, it still finds more: in the sentences both get back with their letters,
Wikipedia's odd lines 88.0% with 58 false spaces (Latin: 85.3%, 63), the review sentences 88.6%
with 3 (83.9%, 7), Leipzig 85.7% with 106 (81.7%, 92). Two things did not help. Looking each piece
of aksara up by its reading, without the lexicon in aksara, found less and gave the wrong é or è
far more often (80% right). Splitting the aksara and then what it leaves together in the Latin
reading too found more, but no more than a lower margin does for as many false spaces: on the
even lines, at about 66 false spaces in Simplified, the aksara alone found 87.9% and both 85.1%.
More letters the transform had right are changed (16 and 14 sentences in Wikipedia, from 11 and
8), nearly all glide spellings given the standard one (*siyaran* → *siaran*, *ruwang* → *ruang*).

*Simplified, KAJ* writes each sentence as KAJ writes Simplified aksara, with a root's last
consonant twice before a suffix (`andhahan.py`), which the rows above do not. Of the 2,118
consonants written twice in the 2,000 Wikipedia sentences, the output writes 1,976 once again and
keeps 142 twice, nearly all in runs of words too close to call, whose letters are kept as
written. 1,468 sentences come back with their own letters, and the boundaries are counted in
those.

The aksara do not say é or è. The transforms read taling as è where they show that its syllable
closes a root or a word (a doubled consonant before a suffix, wignyan, cecak, layar or pangkon
before punctuation or the end, and in Traditional before the word ends its spelling shows), and as
é elsewhere. The segmenter then gives each word it finds, split off or not, the accents of its
standard spelling, and an unknown word made of a root of Robson & Wibisono's and affixes the
root's (`taling.py`). *Taling* in `evaluate.py` counts, wherever the sentence writes é or è, how
often the output agrees:

| | Spelling | Taling | é throughout | Transforms | With the words |
|---|---|---:|---|---|---|
| Review sentences | Simplified | 69 | 78% | 81% | 96% |
| | Traditional | 70 | 77% | 81% | 96% |
| Wikipedia, held out | Simplified | 1,444 | 67% | 69% | 94% (58 è read é, 31 é read è) |
| | Traditional | 1,532 | 66% | 72% | 94% (63, 30) |

These are in the sentences measured before the segmenter left out letters the aksara write. In
all the sentences that now come back with their letters, the last column is 94% and 96% for the
review (78 and 80 of 83) and 94% for Wikipedia (Simplified 2,386 of 2,539; Traditional 2,567 of
2,721).

Of the 89 Wikipedia taling still read otherwise in Simplified, 28 are where the writer's spelling
is not the standard one (*matèri*, *sél*, *akéh*, *kontemporér*), 25 are in words the sources do
not have (*Bètèsda*, *rèflèk*), and 39 in words they do have but that a run of unknown or
wrongly split words hides (*piramidhahénérgi*). The whole-word spellings do nearly all of it;
the roots and affixes add a few words (*dipundèkèk*), because Wikimedia text already has most
affixed words. Inside a word, syllables say little: in Robson & Wibisono's words a closed syllable
before another is è 65% of the time, an open one 62%, so unknown words keep the transforms'
reading. The sentences come to the aksara without the doubled consonants of Simplified spelling,
so these figures do not count that sign.

## Compared with Benny Lin's transliterator

`python tools/compare_bennylin.py --held <held-out file>` runs Benny Lin's transliterator
([bennylin.github.io/transliterasijawa](https://bennylin.github.io/transliterasijawa/), the
version of 12 March 2025 for aksara to Latin and v1.6 for Latin to aksara), unchanged under Node
(`tools/bennylin/harness.js`; its scripts are fetched into a cache, not kept here), beside this
one. It needs Node and `rapidfuzz`. Its page's options are kept, except its *kopas* mode (e is
pepet, é and è taling), which its help gives for text from Javanese Wikipedia.
`--examples OUT` writes, instead of measuring, what each system gives for a seeded sample of
24 sentences and 24 words, with the letters each reading gets wrong, and each library's round
trip for the same sentences.

What matters most is the aksara each writes from Latin: this package's main use is to produce
aksara Jawa (the owner's decision, December 2026). The round trip (below) cannot judge that
alone, since it cannot see aksara that are wrong in a way the reader undoes. So aksara are
compared with aksara written by people, two ways:

- **with the pages**: the words of the held-out Wikisource and Wikipedia pages, mostly books
  printed long before KAJ 2021, each system writing a word's standard spelling;
- **with KAJ 2021's own examples**: the 1,113 words and phrases that *Tata Tulis Aksara Jawa*
  (Tim Kongres Aksara Jawa I Yogyakarta, 2021) gives in aksara with their PUJL, 495 Simplified
  and 618 Traditional (`python tools/kaj_conformance.py <examples>`). They are read off the
  book's tables and checked against its page images, and kept outside this repository, which
  holds no text from a book; the tool takes their path and reports scores only.

The systems do not follow one standard: KAJ 2021 changed spellings the older books use, and Benny
Lin's follows neither throughout. So each comparison is made at several levels, from *exact* to
*every convention aside*, where `tools/aksara_conventions.py` folds away each choice an aksara
writer makes between accepted spellings (murda, mahaprana, swara, nc and nj with nya or na, ha
before an initial nasal cluster, ꦁ ꦂ ꦃ or ꦔ꧀ ꦫ꧀ ꦲ꧀ closing a syllable, a consonant doubled
after layar or before a suffix, ꦃꦲ for h between vowels, ha or a glide between vowels, dirgha,
dirga mure for ai and au, pa cerek, nga lelet and keret, rekan, sy with pengkal, punctuation,
invisibles): what is left is substance, the letters and vowels of the word. A table then counts
how often each writer takes each side of each convention.

### Writing aksara: against the pages

The figures here use the historical `chunks-v1` sample. See
[benchmark inputs](docs/benchmark-inputs.md) to verify a local copy or
reproduce the newer whole-page split.

The words of the held-out pages in their standard spelling, against the aksara the pages write
them in, by occurrences (10,348 words, 106,546 occurrences). Benny Lin's *ketik* is given each
word in its own spelling (ê for pepet, e for taling):

| | As the pages write them | Marks aside | KAJ's nc, nj, nasal aside | Every convention aside | Most common spelling, every convention aside |
|---|---:|---:|---:|---:|---:|
| transliterasi-jawa, Simplified | 85.0% | 87.7% | 89.3% | 97.3% | 94.0% of words |
| transliterasi-jawa, Traditional | 76.4% | 79.4% | 80.2% | 97.3% | 93.9% |
| Benny Lin, *kopas* | 82.1% | 85.2% | 85.3% | 97.3% | 94.0% |
| Benny Lin, *ketik* (its default) | 82.2% | 85.3% | 85.4% | 97.3% | 94.0% |

In substance the four are level: with every convention aside each writes 97.3% of occurrences
as the pages do, with 0.5% of letters wrong. What is left is mostly the input, not the writers:
the standard spellings come from this project's lexicon, which gives some words without the é
or è the pages write (*he*, *den*, *sajrone* for *hé*, *dèn*, *sajroné*); every system misses
the same ones. The differences are in conventions (% of the times each could be used):

| Convention | Pages | Ours, S | Ours, T | Benny Lin | KAJ 2021, S | KAJ 2021, T |
|---|---:|---:|---:|---:|---:|---:|
| nc, nj with nya (ꦚ꧀ꦕ, not ꦤ꧀ꦕ) | 93% | 0% | 100% | 100% | 0% | 100% |
| initial nasal cluster with ha (ꦲꦩ꧀ꦧ) | 0% | 100% | 100% | 0% | 100% | 100% |
| ng, h closing before a consonant as ꦁ, ꦃ | 98% | 100% | 0-6% | 98% | 100% | 6-25% |
| consonant doubled after layar (ꦂꦩ꧀ꦩ) | 0% | 0% | 71% | 0% | 14% | 23% |
| root's consonant doubled before a suffix | 72% | 89% | 1% | 0% | 84% | 2% |
| ꦃꦲ, ꦁꦔ, ꦂꦫ for h, ng, r between vowels | 18% | 13% | 0% | 0% | 15% | 1% |
| initial vowel as swara (ꦄ, not ꦲ) | 19% | 15% | 15% | 0% | 12% | 13% |
| vowel after a vowel as swara (ꦩꦄꦥ꦳꧀) | 7% | 5% | 5% | 0% | 33% | 19% |
| murda (words with any) | 2.2% | 0% | 2.3% | 0% | 4.6% | 5.7% |
| ai, au with dirga mure (ꦱꦤ꧀ꦠꦻ) | 8% | 4% | 4% | 0% | 50% | 38% |
| pa cerek for re, nga lelet for le | 85-88% | 97% | 97% | 97% | 85-89% | 69-89% |

KAJ's examples are few for some of these (6 to 33 cases each), so their shares are rough.
Benny Lin's is the older books' practice without their marks; this one's Simplified is KAJ
Simplified, and its Traditional KAJ Traditional, with the murda and swara the pages write
(the owner's choice). The pages keep the older nc, nj and initial nasal where KAJ changed them
(*banjur*, *nduwé*, *nggawé*); KAJ Traditional writes ng and h closing a syllable as nga and ha
with a pasangan (ꦠꦔ꧀ꦒ, ꦩꦲ꧀ꦏꦺꦴꦠ), which the pages almost never do. The lexicon and the murda
and swara were learned from the other pages of the same corpus, which favours this one in the
first columns. The texts write da mahaprana (ꦣ) only for PUJL's dh (*padha*: 3,141
occurrences of the held-out pages, none for d), as KAJ 2021's own text layer does; it is read as
dha.

### Writing aksara: against KAJ 2021

The [audit of the 14 remaining differences](docs/kaj-audit.md) groups them by
cause and explains how to reproduce the comparison offline.

Each example's PUJL written by each system, in the example's system (KAJ Simplified or
Traditional), against the book. *Exact* is the same code points (U+200B and the like aside);
*joiners aside* also sets ZWNJ aside (KAJ writes a pangkon before a cluster across words without
one: ꦏꦸꦭꦏ꧀ꦏ꧀ꦭꦥ, where this one writes ZWNJ to keep the pangkon visible, as Unicode asks);
*CER* is code points wrong over the book's:

| | Exact, S | T | Joiners aside, S | T | Marks aside, S | T | Every convention aside, S | T | CER, S | T |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| transliterasi-jawa | 91.1% | 96.0% | 91.9% | 96.0% | 97.2% | 97.1% | 98.4% | 99.0% | 2.4% | 1.1% |
| Benny Lin, *kopas* | 71.7% | 77.5% | 71.7% | 77.5% | 78.2% | 87.2% | 97.2% | 96.4% | 8.8% | 5.9% |
| Benny Lin, *ketik* | 72.1% | 78.5% | 72.1% | 78.5% | 78.6% | 88.2% | 97.6% | 97.6% | 8.7% | 5.7% |

By chapter, this one writes every example of the letters, marks and numbers (BAB I) and of the
root words (BAB II A) as KAJ does, conventions aside, and most misses are in the derived words,
loans and names (BAB II B: 96.8% Simplified, 98.5% Traditional, every convention aside). There:

- **Doubling before a suffix, Simplified**: this one doubles where it knows the root (above),
  and misses *sapinteranéa*, where the book's ra and layar
  (ꦱꦥꦶꦤ꧀ꦠꦼꦫꦂꦤ꧀ꦤꦺꦪ) come in the other order from this one's (ꦱꦥꦶꦤ꧀ꦠꦼꦂꦫꦤ꧀ꦤꦺꦪ, layar and ra, as
  KAJ writes an r before a suffix). For -aké after a vowel it writes kk, where KAJ mostly writes
  ha (below): six examples.
- **Murda in names** (p. 20, 22 examples): KAJ's names of the revered (*Kangjeng Sunan Kudus*);
  this one writes murda only for names the owner lists in `katantra/words/jv/murda.tsv`, none so far.
- **A vowel after a** (pp. 73-76): this one writes ha in Javanese words and swara or dirga mure
  in the rest (above), as KAJ does in 32 of its 38 examples. Two words Robson & Wibisono list,
  *taat* and *syair*, KAJ writes with swara (this one: ha); two loans, *baik* and *Zaénal*, it
  writes with ha (this one: swara). Its own rule (p. 142, printed 127) puts panglancar ha in *baik*,
  *jauh*, *saos*, *Zaénal* and swara in *maaf*, *taat*, *safaat*, *bait*, *soal*: by sound, it
  seems, not by origin. After o, i and u this one writes the glide (*soal* ꦱꦺꦴꦮꦭ꧀, *akuarium*),
  where KAJ writes swara in a few loans.
- **éu**: *néutron* keeps the é it is written with (the normalizer keeps a writer's accent on a
  word Robson & Wibisono do not have), and both systems write KAJ's swara u after it
  (ꦤꦺꦈꦠꦿꦺꦴꦤ꧀).

The book contradicts itself in places, and its PUJL and its aksara do not always agree. Such
examples are scored as printed, except the two noted: the k of -aké after a vowel (-kaké) is
written with ha in six examples (*ndadékaké* ꦲꦤ꧀ꦢꦢꦺꦏ꧀ꦲꦏꦺ, *dilakokaké* ꦢꦶꦭꦏꦺꦴꦏ꧀ꦲꦏꦺ, pp. 70-71; JGST
*ndadékhaké*, in seven, *ṅlintokhaké* too) and twice in one (*nglintokaken* ꦔ꧀ꦭꦶꦤ꧀ꦠꦺꦴꦏ꧀ꦏꦏꦼꦤ꧀, p.
70), as a root's k is (*nyoplokaké* ꦚꦺꦴꦥ꧀ꦭꦺꦴꦏ꧀ꦏꦏꦺ). This one writes it twice (the owner's choice, December 2026): KAJ doubles the n of
-i, -ana and -an after a vowel the same way (*nyukanni*, *tambannana*, *tinampannan*), the aksara
texts write such a k twice 1,619 times, once 477 and never with ha, and a reader that does not know the
suffix takes a ha after a pangkon for the start of a word (this one's reads it: above); a consonant
after layar is doubled in some Traditional examples (*karma* ꦏꦂꦩ꧀ꦩ, *parkir*) and not in others;
dha is encoded as da mahaprana (U+A9A3) in 21 examples and as dha in the others, with the same
glyph (read as dha); the rule doubles the n of -ana after a vowel (p. 67), but *dakcritanana* and
*kotampanana* (pp. 68-69), with the prefixes of the person who acts, do not (this one follows
them); ks in a word is ka with pasangan sa murda by a Traditional
rule (p. 141, printed 126: *peksa* ꦥꦼꦏ꧀ꦰ, but *Pak Salim* ꦥꦏ꧀ꦱꦭꦶꦩ꧀), and three Simplified
examples write it so too (*duksina*, *suksma*, *bakso*, pp. 33, 37), though Simplified has no such
rule and uses murda only for honour (pp. 19-20): this one writes ꦱ in Simplified, as the pages
do in nearly every word (1,168 tokens of ks), and ꦰ in Traditional. Simplified swaps no letter
for another to get a conjunct's shape, and the three examples may show a font's glyph rather than
a rule (the owner's decision, December 2026); sy is written two ways a page apart: with
pengkal in *syair* ꦱꦾꦆꦂ and as sa murda in *syiar* ꦯꦶꦄꦂ (printed pp. 59-60), where this one
writes the rekan ꦯ꦳ in both (the book's text layer gives
plain sa for that glyph); *taktik dan strategi* (p. 142) writes *dan* with dha (left out); *hoaks* (p. 142) is written
ꦲꦺꦴꦏ꧀ꦰ꧀, without its a; and some examples give the PUJL without the é the aksara write
(*ekuivalen*, *ingangsokake*).

### Reading aksara

The two do not follow one standard, so the comparison judges each by its own conventions where
they can be told apart:

- **é, è and pepet.** PUJL writes taling é or è and pepet e; Benny Lin's reader writes taling e
  and pepet ê. *Own e* judges each e by its reader's own standard: a taling read as pepet, or a
  pepet as taling, is wrong for both, and the other accents are set aside, so é for è counts for
  neither (é and è are counted on their own).
- **Doubling is not given.** KAJ Simplified writes a root's last consonant twice before a vowel
  suffix (pp. 44-50). Benny Lin's leaves that to the typist (its FAQ: *lanjarran*). Neither
  library is given the doubled spelling: both readings are judged against the sentence as
  written, so a reader of KAJ Simplified aksara has to undo the doubling, and both writers are
  given the sentence as written.
- **nc, nj and a word-initial nasal.** KAJ writes nc and nj with na (p. 38) and a word-initial
  nasal before a stop with ha (p. 40: ꦲꦤ꧀ꦢꦢꦶ); Benny Lin's, like the older books, writes nya
  and no ha (ꦤ꧀ꦢꦢꦶ). *Conventions aside* reads both as one.
- Murda and swara: *marks aside* reads them as the plain letter. Punctuation is not counted.

Aksara to Latin, the 2,000 Wikipedia sentences, each written in aksara and read back, and judged
against the sentence as written. Error rate is edit distance over letters; *own e* is as above;
*pepet-neutral* counts ê as e (so a taling read as e counts against Benny Lin's), and both leave
out Benny Lin's markers (_ for a ha read as a vowel, U+200B for a pangkon):

| Aksara written as | | Error rate, own e | pepet-neutral | Taling as written | Boundaries found, false |
|---|---|---:|---:|---:|---|
| KAJ Simplified | transliterasi-jawa | 1.3% | 1.4% | 94% | 85%, 199 |
| | Benny Lin | 2.7% | 4.9% | 0% | 8%, 153 |
| KAJ Traditional | transliterasi-jawa | 1.1% | 1.3% | 94% | 87%, 216 |
| | Benny Lin | 2.3% | 5.0% | 0% | 8%, 8 |
| Benny Lin's own | transliterasi-jawa | 1.8% | 1.9% | 93% | 83%, 319 |
| | Benny Lin | 2.4% | 4.4% | 0% | 7%, 129 |

Benny Lin's writer puts U+200B between words, which its reader turns back into spaces. No aksara
text carries word marks, and they would give its reader the word breaks as spelling out KAJ
Simplified's doubling would give it the roots, so they are taken out of its aksara before either
reader sees them (`BennyLin.to_plain_aksara`), in the round trip too.

On KAJ Simplified aksara, with each e by its own standard, this one has fewer errors in 1,207
sentences, Benny Lin's in 257, 536 tied (sign test p ≈ 4e-136; difference 1.4 points, 95%
interval 1.4 to 1.5): Benny Lin's keeps the consonants KAJ Simplified writes twice
(*kecamattan*). On its own aksara, which do not double them, this one has fewer in 883, Benny
Lin's in 403 (p ≈ 7e-41; 0.6 points, 0.5 to 0.7). Counting é and è too, Benny Lin's reader does not try to recover them (2.9 points on KAJ
Simplified). KAJ Traditional aksara still carry conventions Benny Lin's does not follow (a
consonant written twice after layar, ꦏꦂꦠ꧀ꦠ), so that row is not like for like. Benny Lin's
reader writes no word spaces but at punctuation; this one finds the words itself. Its commonest
errors are a taling where the sentence writes a plain e (Wikipedia often leaves the accent out),
and a glide or a ha kept in a run it leaves whole, which `evaluate.py` does not count for ha,
since it sets h aside. Benny Lin's commonest are a ha left out, a y
or w written between vowels (*Indonèsiya*), and on KAJ Simplified aksara the doubled consonant.

### The round trip

The fairest test needs no shared standard: each library writes properly spelled Latin in aksara
by its own conventions, reads its own aksara back, and is judged against the sentence it was
given (`--round-trip-only` measures only this). Capitals are set aside, since aksara have none;
*tidied* takes out Benny Lin's markers (_ and U+200B), makes spaces single and drops spaces before
punctuation, on both sides, as any user would; *own e* is as above. Benny Lin's aksara go to its
reader without the U+200B its writer puts between words (above). Edits per 100 characters of the
2,000 Wikipedia sentences, tidied:

| Latin given | transliterasi-jawa, Simplified | Traditional | Benny Lin, *kopas* | *ketik* |
|---|---:|---:|---:|---:|
| as written (PUJL), own e | 3.40 | 2.96 | 15.72 | 19.47 |
| as written (PUJL), against its accents | 3.52 | 3.07 | 21.16 | 17.38 |
| accents dropped, own e | 3.53 | 3.09 | 17.14 | 19.47 |
| accents dropped, final a as o, own e | 3.78 | 3.33 | 20.23 | 22.56 |
| accents dropped, pre-1972 spelling, own e | 3.70 | 3.24 | 28.74 | 31.08 |

From PUJL, with each e by its own standard, this one (Simplified) needs fewer edits than Benny
Lin's *kopas* in 1,983 sentences, more in 7 (12.3 per 100 characters, 95% 12.2 to 12.5). Most of
it is spaces: without the U+200B, Benny Lin's reader writes almost none, and gets 0.6% of words
right, to this one's 72.6% (12.5 space edits per 100 characters, to 1.8). Letters alone, this one
still makes fewer (0.8 per 100 characters, 0.6 in Traditional, to 2.7), and less punctuation (0.16
to 0.63). What this one gets wrong is mostly spaces it does not find (*lagimacakoran*). Before it
found the words in the aksara (December 2026), it needed 4.85 and 4.00 edits per 100 characters,
got 63.3% of words right, and made 1.7 letter edits per 100 characters. *Ketik* writes every e as taling and reads
every taling as e: held to its own standard, its pepet come back wrong. A round trip cannot see
aksara that are wrong in a way the reader undoes, so it goes with the comparison of the aksara
with the pages, not in place of it.

Each library is also held to itself: are its aksara from a respelling the ones it writes for the
proper spelling? (For *ketik*, the ones *kopas* writes, since *ketik* reads every e as taling.)
That asks only whether it sees through the spelling, not which standard is right. Of the 2,000
sentences, with accents dropped: this one 91.0%, Benny Lin's *kopas* 44.1%, *ketik* 10.1%; with
final a as o too: 81.1%, 10.2%, 2.5%; in the pre-1972 spelling: 82.8%, 3.2%, 0.6%. This one's
normalizer restores the accents and spellings before writing; Benny Lin's has none.

## Limits

- A space goes in only where the reading with it is clearly cheaper than every reading without
  it, so a run that could be one word (an unknown word, or a stem with affixes) stays whole:
  *udanéderes* stays so, because *udan éderes* is not far behind *udané deres*. About one
  boundary in eight is left out this way.
- Words are weighed one at a time, without context, so of two readings that both make words
  (*kayane ken*, *kaya neken*) the commoner words win.
- The lexicon folds accents (Wikipedia writes é, è and e for the same vowel), so it says nothing
  about which e a word has: the taling step decides that, from its spellings (above).
- A ha between vowels is dropped when the word without it is commoner (*ꦠꦲꦸꦤ꧀* *taun*, not
  *tahun*). Otherwise no letters change.
- The lexicon in aksara is written in KAJ's spelling, as jv-Java-t-jv-latn writes it. Aksara spelled
  otherwise (a glide, a ha or a doubled consonant other writers write or leave out) are found
  through the transform's reading of them, as the Latin segmenter would, and less well.

## References

- E. M. Uhlenbeck, "Systematic Features of Javanese Personal Names", *Word* 25 (1969): 321–335.
