# transliterasi-jawa

Aksara Jawa to Latin (PUJL, the everyday Latin spelling of Javanese), with word spaces.

Aksara Jawa write no spaces. The transforms in [cldr-rbt](https://github.com/iwsfutcmd/cldr-rbt)
put a space only where the aksara themselves show that a word ends, so most words run together:
*ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ* comes out *akuharepmangansega*. This package adds the rest from a dictionary:
*aku arep mangan sega*.

```sh
git clone --recurse-submodules https://github.com/iwsfutcmd/transliterasi-jawa
pip install -e .
python -m transliterasi_jawa ꦲꦏꦸꦲꦉꦥ꧀ꦩꦔꦤ꧀ꦱꦼꦒ                 # aku arep mangan sega
python -m transliterasi_jawa --traditional ꦥꦱꦂꦏꦺꦴꦠ        # pasar kota
python -m transliterasi_jawa --latin manganhati              # mangan ati
```

```python
from transliterasi_jawa import transliterate, segment
transliterate("ꦲꦶꦏꦶꦲꦤ")             # 'iki ana'
transliterate(aksara, traditional=True)
segment("akuharepmangansega")   # PUJL already: spaces only
```

## How it works

1. **Transform.** jv-Latn-t-jv-java reads Simplified spelling and jv-Latn-t-jv-java-m0-trad
   Traditional spelling (*Tata Tulis Aksara Jawa*, Kongres Aksara Jawa I, 2021). They are compiled
   with PyICU from `vendor/cldr-rbt`.
2. **Segment** ([segment.py](src/transliterasi_jawa/segment.py)). Each run of letters is read as
   the cheapest sequence of words, a word costing −log of its frequency and each space a little
   more. A space is kept only where the cheapest reading without it costs clearly more (the
   *margin*), so a run that is one word, or could be, stays whole. A word is:
   - in Robson & Wibisono, or found at least 20 times in Wikimedia text and four letters long or
     more; one found only in Wikimedia text, mostly names, costs more;
   - a stem found at least 20 times, with a prefix and up to two suffixes, which PUJL writes
     joined to it (*udané*, *sirahku*, *dipunarepaken*);
   - with a ha between two vowels left out, which Traditional spelling, and Simplified inside a
     word, write (*ꦩꦲꦺꦴꦱ꧀* maos);
   - after a ha that is dropped, since the aksara write ha at the start of a word that begins with
     a vowel and PUJL does not (*ꦩꦔꦤ꧀ꦲꦠꦶ* *mangan ati*, *ꦲꦶꦏꦶꦲꦤ* *iki ana*);
   - anything else, at a high cost for each letter, so that one unknown word does not stop the
     rest of its run from being split.

   Two words that repeat, or that the lexicon hyphenates and whose consonants repeat, are joined
   with a hyphen (*anak-anak*, *bola-bali*, *pangarep-arep*). The segmenter changes no letters,
   except that it drops a silent ha.

## Data

- `data/rw.txt`: the Javanese words of Stuart Robson and Singgih Wibisono, *Javanese English
  Dictionary* (Periplus, 2002): the words of its headwords, derived forms and set phrases, each
  once, sorted, with nothing else from the book (no glosses, labels, phrases or examples). Made by
  [tools/rw_words.py](tools/rw_words.py) from the EPUB.
- `data/wikimedia.tsv`: word counts from the Javanese Wikipedia, Wikisource and Wiktionary (dumps
  of December 2026), every word seen twice or more, in the articles and lines that pass the
  spelling checks below. One article in 16 is held out of the counts.
  Made by [tools/count_wikimedia.py](tools/count_wikimedia.py). From text under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), by the contributors to those
  projects; shared under the same licence.
- `data/leipzig.tsv`: word counts from the Javanese web corpora of the
  [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/en/download/Javanese)
  (jav-id_web_2013_30K and jav-id_web_2015_30K), every word seen twice or more, from the
  sentences that pass the spelling checks below; one in 16 is held out. Made by
  [tools/count_leipzig.py](tools/count_leipzig.py). The corpora are under CC BY (D. Goldhahn,
  T. Eckart and U. Quasthoff, "Building Large Monolingual Dictionaries at the Leipzig Corpora
  Collection: From 100 to 200 Languages", LREC 2012); so are these counts.
- `data/lexicon.tsv`: all three together, without the English glosses that the EPUB sets in bold
  by mistake ([tools/build_lexicon.py](tools/build_lexicon.py)). This is what the segmenter
  reads.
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

`python tools/evaluate.py` writes each sentence in aksara, reads it back, and compares the word
boundaries with the sentence's own spaces. *Found* is the share of its boundaries that come back;
*false* counts spaces put inside a word.

| | Spelling | Boundaries | Transform alone: found, false | With the segmenter: found, false |
|---|---|---:|---|---|
| Review sentences | Simplified | 451 | 21%, 1 | 77%, 2 |
| | Traditional | 460 | 38%, 3 | 81%, 2 |
| Wikipedia, held out | Simplified | 10,610 | 12%, 20 | 79%, 60 |
| | Traditional | 11,395 | 35%, 80 | 81%, 86 |
| Leipzig web, held out | Simplified | 8,585 | 13%, 26 | 76%, 53 |
| | Traditional | 8,969 | 34%, 87 | 80%, 81 |

The Leipzig sentences are not in this repository: `tools/count_leipzig.py --held` writes them,
and `python tools/evaluate.py <file>` measures them. Adding the Leipzig counts to the lexicon
took these from 75% and 78% to 76% and 80%, with no more false spaces; the other figures moved by
one boundary in a hundred or less.

The costs (`Settings` in segment.py) were tuned on half of the Wikipedia sentences, for as many
boundaries as possible with false spaces kept under 1%; on the other half alone the figures are
79% and 23 false of 5,168 (Simplified), 81% and 37 false of 5,597 (Traditional). Most of the false
spaces left are in names and foreign words (*Handy Smurf*, *Kumenan*), and some are Wikipedia's
own spelling (*dipun-gantos*). Half the Wikipedia sentences are skipped, because their letters do
not come back the same from aksara (old spellings like *djawa*, foreign letters).

## Limits

- A space goes in only where the reading with it is clearly cheaper than every reading without
  it, so a run that could be one word (an unknown word, or a stem with affixes) stays whole:
  *udanéderes* stays so, because *udan éderes* is not far behind *udané deres*. About one
  boundary in five is left out this way.
- Words are weighed one at a time, without context, so of two readings that both make words
  (*kayane ken*, *kaya neken*) the commoner words win.
- The lexicon folds accents (Wikipedia writes é, è and e for the same vowel), so it says nothing
  about which e a word has: the transform decides that.
- A ha between vowels is dropped when the word without it is commoner (*ꦠꦲꦸꦤ꧀* *taun*, not
  *tahun*). Otherwise no letters change.
- PUJL only: JGST output (`m0-jgst`) is not segmented yet.
