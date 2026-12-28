# Experimental byte-buffer dictionaries

Version 2 holds all five lookup tables of the release SQLite database.
The Python benchmark can use this immutable buffer for all five without
opening SQLite. Conversion still uses the Python code and other resources,
such as name lists and XML rules. SQLite remains the release format.
The wheel includes an opt-in Rust binding. The experimental dictionary and
benchmark code stay outside the wheel.

## Reproduce

Run from a checkout with stock ICU4X and the bundled rules. Choose a fresh
output path. The builder refuses to overwrite existing files.

```sh
python tools/build_aksara_dictionary.py
python tools/build_packed_dictionary.py /tmp/jawa.bin
python tools/benchmark_packed.py /tmp/jawa.bin --fixtures tests/fixtures/conformance.json
python tools/benchmark_packed.py /tmp/jawa.bin
python tools/benchmark_packed.py /tmp/jawa.bin --traditional
python tools/benchmark_packed.py /tmp/jawa.bin --normalize --corpus wikipedia
python tools/benchmark_packed.py /tmp/jawa.bin --corpus wikipedia --repeat 1
python tools/benchmark_packed.py /tmp/jawa.bin --corpus wikipedia --traditional --repeat 1
```

The builder verifies each row against the source, including the order of
tied spelling and reading counts. Use the same checkout to build both
files. Rebuild any experimental version 1 file before using these tools.

## Python binding

Use the same version of the source checkout and wheel. Construct
`transliterasi_jawa.experimental.PackedNormalizer(path)` once and call it with
each document. It loads and validates the file once, shares immutable data
across threads and releases the GIL during normalization. It accepts Unicode
text encodable as UTF-8. No SQLite connection is needed during normalization.

The normalization benchmark runs Python with SQLite, Python with packed
data and the Rust binding in fresh processes. It compares output hashes and
reports startup, throughput and peak memory. Run
`python tools/check_rust_core.py /tmp/jawa.bin` for case-by-case comparisons.

### Memory mapping

The opt-in `PackedNormalizer(path, mmap=True)` maps a local file read-only.
Use this only when you can guarantee the file stays immutable for the entire
lifetime of every instance. Concurrent writes or truncation can crash the
process. Deploy updates to new paths. Use the default copied mode if the
file can change or the platform does not support mapping.

Five fresh processes per mode on Apple silicon and Python 3.13 measured
the following medians for normalization of 2,000 Wikipedia sentences.
First use includes imports, data validation and the first conversion.
The corpus time includes calls across the Python boundary. Outputs matched.

| Python call | First use | Corpus | Peak RSS |
| --- | ---: | ---: | ---: |
| Python with SQLite | 32.9 ms | 156 ms | 34.6 MiB |
| Python with packed tables | 32.1 ms | 139 ms | 48.1 MiB |
| Rust, copied | 30.4 ms | 12 ms | 41.8 MiB |
| Rust, mapped | 29.1 ms | 12 ms | 41.7 MiB |

Validation checks the CRC of the whole file in either mode. Mapping avoids
a private file copy and allows the OS to share file-backed pages. The
single-process peak was practically unchanged here. The default remains
copied storage.

## Wire format

Integers are unsigned little-endian. The 76-byte header holds the eight
bytes `JAWADICT`, version 2 (u32), the SQLite source fingerprint (32 bytes),
the Latin frequency sum (u64), five table lengths in bytes (u32 each) and
an IEEE CRC-32 (u32) of the header and tables excluding the checksum field.
These checks detect accidental damage and stale inputs. Use trusted builds.

Each table starts with a directory of u32 offsets from its own start. The
first offset in bytes divided by four minus one gives the bucket count.
The last offset equals the table length. Look up a key by CRC-32 modulo the
bucket count. Search between adjacent offsets for the complete key and any
required flag. Records have a u8 key length, u16 value length, u32 flags,
key bytes and value bytes. Text is UTF-8 except for aksara keys.

1. **Aksara.** Use the low bytes of U+A980 through U+A9DF and U+200C only.
   Bits 0 and 1 indicate Simplified and Traditional respectively, bit 2
   denotes reference membership, and the upper 29 bits hold the count.
   The value is the spelling.
2. **Latin.** Bits 0 and 1 indicate frequency and spelling data independently.
   The frequency count and reference flag use the same layout as above.
   When bit 1 is set the value starts with the spelling total shifted left
   by one. Bit 0 of this u32 marks keys containing e for which the Python
   `native` check protects a native spelling during accent recovery.
   Ordered spelling variants follow.
3. **Readings.** The value is a sequence of ordered JGST variants.
4. **Hyphenated pairs.** The key joins two Latin keys with a NUL byte.
   The value is empty.
5. **Hyphen positions.** Each byte is a character offset into the Latin key.

A variant stores a u8 byte length, a u32 count shifted left by one with
reference membership in bit 0, and the spelling. Length zero reuses the key.
Read variants until the end of the record. This preserves source order and
distinguishes missing counts from zero.

## Full-table comparison

Two independent stock builds at the same source fingerprint produced
identical bytes. These sizes use gzip level 6 on each complete file.

| Format | Bytes | Gzip bytes |
| --- | ---: | ---: |
| SQLite | 22,405,120 | 7,026,154 |
| Packed v2 | 15,437,305 | 7,102,509 |

The following medians use three fresh workers per backend, alternating
order on Apple Silicon, CPython 3.13 and stock ICU4X. First call includes
library import and dictionary loading after receiving prepared inputs.
Corpus time excludes that call and output hashing. Peak RSS covers the
worker through the corpus pass. Output digests matched within each pair.

| Operation | Format | First call | Corpus | Peak RSS |
| --- | --- | ---: | ---: | ---: |
| Read 156 review sentences, Simplified | SQLite | 51.6 ms | 261 ms | 46.2 MiB |
| | Packed | 39.4 ms | 263 ms | 53.5 MiB |
| Read 156 review sentences, Traditional | SQLite | 48.1 ms | 256 ms | 40.8 MiB |
| | Packed | 38.4 ms | 250 ms | 49.8 MiB |
| Normalize 2,000 Wikipedia sentences | SQLite | 35.9 ms | 181 ms | 39.2 MiB |
| | Packed | 32.1 ms | 148 ms | 50.1 MiB |

The full buffer saves about 31% uncompressed. Loading the entire file in
Python raises peak memory and the compressed file is about 1% larger.
Keep SQLite in Python releases while testing the buffer in native runtimes.

## Latin segmentation

The [experimental segmenter](../README.md#try-native-latin-segmentation) uses
the same v2 file as normalization. Use the following commands to compare
Python, Rust and mapped storage with identical inputs. Add `--traditional`
to run the Traditional reader.

```sh
python tools/benchmark_packed.py /tmp/jawa.bin --segment --corpus wikipedia
python tools/benchmark_packed.py /tmp/jawa.bin --segment --corpus review --unspaced
```

These medians use three fresh processes on Apple silicon with CPython 3.13.
Wikipedia contains 2,000 original lines. The review test removes whitespace
within each of 156 lines before timing. First use includes import, loading
and the first conversion. Corpus time includes calls through Python.
All four modes produced matching output hashes on each input set.

| Input | Python + SQLite | Rust copied | Rust mapped |
| --- | ---: | ---: | ---: |
| Wikipedia, Simplified | 408 ms | 36 ms | 38 ms |
| Wikipedia, Traditional | 355 ms | 30 ms | 30 ms |
| Unspaced review, Simplified | 200 ms | 14 ms | 14 ms |
| Unspaced review, Traditional | 153 ms | 9 ms | 9 ms |

On Wikipedia the copied Rust reader took 30.0 ms at first use for Simplified
and 26.7 ms for Traditional, compared with 39.2 and 37.4 ms for SQLite.
Peak RSS changed from 46.1 to 42.4 MiB for Simplified and from 40.3 to
42.1 MiB for Traditional. These tests measure the Latin segmentation stage
alone. Direct aksara reading has a separate search and transform cost.
