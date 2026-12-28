# Experimental Javanese core

This Rust library reads the [v2 dictionary](../../docs/packed-dictionary.md)
and implements the default Latin spelling normalization used by
`transliterasi_jawa.normalize`. It has no Python, SQLite, filesystem or ICU
dependency. Python uses its existing implementation by default and exposes this crate
through the optional [PackedNormalizer binding](../../README.md#try-native-normalization).

The caller supplies trusted bytes and the expected 32-byte source fingerprint
for the release. In the checkout, `bytes.fromhex(aksara_segment.checksum())`
gives this fingerprint. Supply it independently of the file being opened.

```rust
use jawa_core::{Dictionary, Error};

fn check(bytes: &[u8], fingerprint: &[u8; 32]) -> Result<(), Error> {
    let dictionary = Dictionary::open(bytes, fingerprint)?;
    assert_eq!(dictionary.normalize("dheweke lungo"), "dhèwèké lunga");
    Ok(())
}
```

Open once and reuse the dictionary. It borrows the buffer, checks the header,
fingerprint, table bounds and CRC on open, and decodes records on demand.
Lookups take exact dictionary keys. Variant order matters for ties.
Normalization returns an owned UTF-8 string. Personal spellings, analysis
spans, segmentation and script conversion remain outside this crate.

## Verification

Use a current stable Rust toolchain. From the repository root, with the
stock Python package and submodules available, run the following commands
with a fresh dictionary path. The optional WebAssembly check uses Node.js.

```sh
cargo test --locked --manifest-path rust/jawa-core/Cargo.toml
python tools/build_aksara_dictionary.py
python tools/build_packed_dictionary.py /tmp/jawa.bin
rustup target add wasm32-unknown-unknown
python tools/check_rust_core.py /tmp/jawa.bin --wasm
```

The native check compares all five tables against SQLite, including both
orthographies, variant order, reference flags and hyphen positions. Both
targets check default normalization on the public fixtures, every Latin key,
1,000 seeded Unicode samples and four spellings of both evaluation corpora.
This exercises agreement with the reference. Unicode data versions may differ
between Rust and Python, particularly for newly assigned characters.

The WebAssembly test embeds the dictionary and expected results in a temporary
test build and requires zero host imports. Its size includes the test data.
Keep generated files out of releases.

On Apple silicon with Python 3.13, five warm passes over the same 2,000
Wikipedia lines gave medians of 148.7 ms for Python with SQLite and 10.1 ms
for native release Rust with packed data. The check times normalization and
collection of the results. It excludes startup, dictionary loading, bindings
and the rest of the transliteration pipeline. Timings are informational.
