# Experimental Javanese core

This Rust library reads the [v2 dictionary](../../docs/packed-dictionary.md)
and implements the default Latin operations `normalize` and `segment`. It has no Python, SQLite, filesystem or ICU
dependency. Python uses its existing implementation by default and exposes this crate
through the optional [normalization](../../README.md#try-native-normalization)
and [segmentation](../../README.md#try-native-latin-segmentation) bindings.

The caller supplies trusted bytes and the expected 32-byte source fingerprint
for the release. In the checkout, `bytes.fromhex(aksara_segment.checksum())`
gives this fingerprint. Supply it independently of the file being opened.

```rust
use jawa_core::{Dictionary, Error, Segmenter};

fn check(bytes: &[u8], fingerprint: &[u8; 32], defaults: &str) -> Result<(), Error> {
    let dictionary = Dictionary::open(bytes, fingerprint)?;
    assert_eq!(dictionary.normalize("dheweke lungo"), "dhèwèké lunga");
    let simple = Segmenter::simplified(&dictionary, defaults);
    let traditional = Segmenter::traditional(&dictionary);
    assert_eq!(simple.segment("manganhati"), "mangan ati");
    assert_eq!(simple.segment("tulissan"), "tulisan");
    assert_eq!(traditional.segment("tulissan"), "tulissan");
    Ok(())
}
```

Open once and reuse the dictionary. It borrows the buffer, checks the header,
fingerprint, table bounds and CRC on open, and decodes records on demand.
Lookups take exact dictionary keys. Variant order matters for ties.
Both operations return owned UTF-8 strings.

## Latin segmentation

Supply the contents of [data/jgst_defaults.tsv](../../data/jgst_defaults.tsv)
from the same trusted checkout as the packed dictionary for Simplified
readings. The caller is responsible for matching the two resources. Reuse
the segmenter so it can retain its index over the borrowed TSV. Traditional
readings need only the packed dictionary.

The input is Latin text such as a raw PUJL reading. Candidates compete
by frequency, affix costs and spelling evidence. A space requires the same
margin over the best competing path as Python. The Simplified reader
checks whether spelling a candidate with its suffixes would reconstruct
the doubled consonants. This check is limited to keys that reduce to ASCII
after folding. The reader also restores taling accents and hyphens.

Custom scoring, personal spellings, analysis spans, direct aksara
segmentation and script conversion remain outside this crate.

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
The same checks compare both segmentation systems on the public cases,
original lines, unspaced and round-tripped review text, and Unicode probes.
Add `--extended` for raw Wikipedia readings and derived Simplified forms.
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

For Latin segmentation on those 2,000 lines as written, five warm passes
gave medians of 310.1 ms in Python and 32.5 ms in native Rust for Simplified
readings. Traditional readings took 246.5 ms and 27.8 ms respectively.
These timings cover Latin text with existing spaces. Long unspaced runs
require more candidate lookups.
