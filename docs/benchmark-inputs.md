# Reproducing the evaluation inputs

Run `python tools/benchmark_inputs.py` to verify the two public sentence
files. The [manifest](../data/eval/benchmarks.json) records SHA-256 and
nonblank record counts. Text fingerprints treat CRLF as LF and preserve
all other bytes, including accents, blank lines and record order. Reordering
Wikipedia changes which lines belong to the tuning and validation sets.

## Wikimedia samples

Both samples came from the December 1, 2026 Javanese Wikisource and
Wikipedia pages-articles XML dumps. The manifest records the SHA-256 of
each compressed file and the exact repository revision for each rebuild.
The table gives the results after filtering to words with standard spellings
in the writer comparison at `9dd2d90`. One TSV row can represent many tokens.

| Sample | Split unit | Held TSV rows | Scored words | Scored tokens |
| --- | --- | ---: | ---: | ---: |
| chunks-v1 | Up to 20,000 characters | 50,243 | 10,348 | 106,546 |
| pages-v1 | Whole page | 47,673 | 11,157 | 107,678 |

Use `chunks-v1` to reproduce the older README figures. Its training file
matches `katantra/words/jv/aksara.tsv` exactly. Different chunks of one page
could land in both partitions. Use `pages-v1` for a new whole-page experiment.
Its extractor also uses a different version of the segmenter. A model trained
on the older split can have seen parts of the newer evaluation pages.
To measure generalization to unseen pages, train and evaluate on opposite
partitions of the **same** split. Compare revisions on identical inputs.

## Verify a local rebuild

Use a separate checkout of the sample revision with its pinned cldr-rbt
submodule. Run the extraction there with PyICU (ICU 78.2 for these builds)
and absolute paths for the dump files and the output directory. Leave the
bundled training file untouched.

```sh
TRANSLITERASI_JAWA_ICU4X=0 python tools/aksara_spellings.py \
    --out "$OUT/training.tsv" --held "$OUT/held.tsv" \
    "$JVWIKISOURCE_DUMP" "$JVWIKI_DUMP"
```

Back in the current checkout, choose the matching sample name.

```sh
python tools/benchmark_inputs.py --sample pages-v1 \
    --training "$OUT/training.tsv" --held "$OUT/held.tsv"
python tools/compare_bennylin.py --held "$OUT/held.tsv" --to-aksara-only --json "$OUT/scores.json"
```

Verification exits with an error for a mismatched file. The comparison tool
also accepts other corpora and labels them `unregistered`. Its report records
the held file's fingerprint, row count and sample name without the local path.
For a new partition add a new sample entry, retaining the older hashes.
Keep the dump files and extracted corpora outside the repository.
