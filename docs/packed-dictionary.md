# Experimental byte-buffer dictionaries

The experiment replaces point lookups for aksara words and Latin frequencies.
They account for most dictionary work during segmentation. A byte buffer
lets a caller provide these tables directly to a runtime with no filesystem.
SQLite remains the release format. No experimental data or code ships in
the Python wheel.

## Reproduce

Run from a checkout with stock ICU4X and the bundled rules. Choose a fresh
output path. The builder refuses to overwrite existing files.

```sh
python tools/build_aksara_dictionary.py
python tools/build_packed_dictionary.py /tmp/jawa.bin
python tools/benchmark_packed.py /tmp/jawa.bin --fixtures tests/fixtures/conformance.json
python tools/benchmark_packed.py /tmp/jawa.bin
python tools/benchmark_packed.py /tmp/jawa.bin --traditional
python tools/benchmark_packed.py /tmp/jawa.bin --corpus wikipedia --repeat 1
python tools/benchmark_packed.py /tmp/jawa.bin --corpus wikipedia --traditional --repeat 1
```

The builder checks each entry against SQLite, including the preferred spelling,
dictionary flag, frequency and applicability to each spelling system. The
benchmark prepares the same raw aksara inputs once, launches fresh workers,
warms the reader with the first sentence, then times reading the corpus.
It alternates order between repetitions and fails on any output digest
difference. Both workers retain the same Latin lookup cache size and use
SQLite for normalization forms, learned readings and hyphen data. Startup,
buffer loading, fixture checks and output hashing are outside the timing.

## Format version 1

All integers are unsigned little-endian. The 60-byte header contains eight
ASCII bytes `JAWADICT`, a 32-bit version, the 32 raw bytes of the source
fingerprint from SQLite, then four 32-bit fields in this order.

1. Bucket count per table, normally 262,144.
2. Aksara table length in bytes.
3. Latin table length in bytes.
4. CRC-32 of the two concatenated tables, as computed by `zlib.crc32`.

The aksara table precedes the Latin table. Each starts with an array of
32-bit byte offsets relative to that table, one per bucket and one final
offset equal to the table length. Bucket `crc32(key) % bucket_count` extends
from its offset to the next offset, exclusive. Equal offsets mean an empty
bucket. Scan records in that range and compare the entire encoded key and
system before accepting a match.

Each record consists of an 8-bit key length, an 8-bit spelling length, a
32-bit flags and count field, the key bytes and the UTF-8 spelling bytes.
Lengths count bytes. Bits 0 and 1 select Simplified and Traditional. Shared
entries set both. Bit 2 records membership in the reference word list.
The remaining 29 bits hold the count. Latin frequency records use zero
system bits, UTF-8 keys and an empty spelling. Missing frequencies have no
record. A frequency of zero is a valid record.

Aksara keys use the low byte of each code point in U+A980 through U+A9DF
or U+200C. Validate that alphabet first. The non-joiner uses byte 0x0C,
outside the other letters' range. This encoding preserves the distinction
without a UTF-8 prefix on every letter.

The Python reader borrows immutable bytes using memory views. Use trusted,
locally generated inputs. The fingerprint checks the source version and the
checksum catches accidental damage. The prototype does not authenticate files
or validate an arbitrary third-party directory.

## Results

Two independent builds using the same release database were byte-identical.
There were 272,075 physical aksara rows, including 149,425 shared by both
orthographies. They represent 217,544 Simplified and 203,956 Traditional
entries. An independent Rust reader compiled to WebAssembly without host
imports also returned the expected values for all 421,500 aksara entries,
226,920 Latin frequencies and three missing keys. That external check passed
the encoded keys and buffer into the module. The rest of the linguistic
pipeline still runs in Python.

For an equivalent SQLite size comparison, copy just the release `words` table
and non-null `latin(key, frequency, rw)` rows into a fresh database using
the original primary keys and `WITHOUT ROWID`. Run `VACUUM` and compress
each file independently with gzip level 6.

| Two tables | Bytes | Gzip bytes |
| --- | ---: | ---: |
| SQLite | 15,712,256 | 5,077,828 |
| Packed | 11,340,760 | 5,683,793 |

The buffer saves about 28% uncompressed and costs about 12% more compressed.
The current Python experiment holds the entire buffer in memory. SQLite can
read pages as needed. Disk savings alone cannot establish lower peak RSS.

All 51 shared cases from the expanded fixture set passed, including 12 exact
inverse checks. Output digests agreed for both corpora and both systems.
The following elapsed times come from CPython 3.13 on Apple Silicon with
stock ICU4X. Review timings are medians of three fresh workers per backend.
The larger corpus has only one paired run per system and SQLite ran first,
so treat differences as preliminary.

| Corpus | System | SQLite | Packed |
| --- | --- | ---: | ---: |
| 156 review sentences | Simplified | 0.445 s | 0.428 s |
| 156 review sentences | Traditional | 0.435 s | 0.417 s |
| 2,000 Wikipedia sentences | Simplified | 37.137 s | 35.051 s |
| 2,000 Wikipedia sentences | Traditional | 34.105 s | 33.174 s |

Keep the experiment separate until a full data representation can meet
download and memory targets. Measure peak memory and cold startup with all
tables present before considering a release change.
