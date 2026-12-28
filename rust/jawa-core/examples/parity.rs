//! Differential test driven by tools/check_rust_core.py.
use jawa_core::{Dictionary, Segmenter};

fn field<'a>(bytes: &mut &'a [u8]) -> &'a str {
    let (len, rest) = bytes.split_at(4);
    let (text, rest) = rest.split_at(u32::from_le_bytes(len.try_into().unwrap()) as usize);
    *bytes = rest;
    std::str::from_utf8(text).unwrap()
}

fn check<'a>(data: &'a [u8], cases: &[u8]) -> Dictionary<'a> {
    let (fingerprint, mut rest) = cases.split_at(32);
    let dict = Dictionary::open(data, fingerprint.try_into().unwrap()).unwrap();
    let mut count = 0;
    while !rest.is_empty() {
        let input = field(&mut rest);
        let expected = field(&mut rest);
        assert_eq!(dict.normalize(input), expected, "case {count} {input:?}");
        count += 1;
    }
    assert!(count > 0);
    #[cfg(not(target_arch = "wasm32"))]
    println!("Matched {count} normalization cases");
    dict
}

const DEFAULTS: &str = include_str!("../../../data/jgst_defaults.tsv");

fn check_segments(dict: &Dictionary, mut rest: &[u8]) {
    let simple = Segmenter::simplified(dict, DEFAULTS);
    let traditional = Segmenter::traditional(dict);
    let mut count = [0; 2];
    while !rest.is_empty() {
        let mode = rest[0] as usize;
        rest = &rest[1..];
        let text = field(&mut rest);
        let expected = field(&mut rest);
        let reader = [&simple, &traditional][mode];
        assert_eq!(
            reader.segment(text),
            expected,
            "segment {mode} {:?} {text:?}",
            count
        );
        count[mode] += 1;
    }
    assert!(count.iter().all(|n| *n > 0));
    #[cfg(not(target_arch = "wasm32"))]
    println!(
        "Matched {} Simplified and {} Traditional segmentations",
        count[0], count[1]
    );
}

#[cfg(target_arch = "wasm32")]
fn main() {
    let dict = check(
        include_bytes!(env!("JAWA_DICT")),
        include_bytes!(env!("JAWA_CASES")),
    );
    check_segments(&dict, include_bytes!(env!("JAWA_SEGMENTS")));
}

#[cfg(not(target_arch = "wasm32"))]
fn benchmark(label: &str, lines: &[&str], convert: impl Fn(&str) -> String) {
    let mut times = Vec::new();
    for _ in 0..5 {
        let start = std::time::Instant::now();
        let results = lines.iter().map(|s| convert(s)).collect::<Vec<_>>();
        times.push(start.elapsed());
        std::hint::black_box(results);
    }
    times.sort_unstable();
    println!(
        "Rust {label} median on {} lines {:.1?}",
        lines.len(),
        times[2]
    );
}

#[cfg(not(target_arch = "wasm32"))]
fn main() {
    use jawa_core::{Frequency, System, Variant, Word};
    use std::{env, fs, str::Split};
    fn number(s: &str) -> u32 {
        s.parse().unwrap()
    }
    fn frequency(n: &str, rw: &str) -> Frequency {
        Frequency {
            count: number(n),
            reference: rw == "1",
        }
    }
    fn variants<'a>(mut fields: Split<'a, char>) -> impl Iterator<Item = Variant<'a>> {
        std::iter::from_fn(move || {
            Some(Variant {
                text: fields.next()?,
                count: number(fields.next().unwrap()),
                reference: fields.next().unwrap() == "1",
            })
        })
    }

    let mut args = env::args_os().skip(1);
    let data = fs::read(args.next().unwrap()).unwrap();
    let cases = fs::read(args.next().unwrap()).unwrap();
    let dict = check(&data, &cases);
    let tables_path = args.next().unwrap();
    let corpus = fs::read_to_string(args.next().unwrap()).unwrap();
    let segments = fs::read(args.next().unwrap()).unwrap();
    check_segments(&dict, &segments);
    let lines = corpus.lines().collect::<Vec<_>>();
    benchmark("normalization", &lines, |s| dict.normalize(s));
    let simple = Segmenter::simplified(&dict, DEFAULTS);
    let trad = Segmenter::traditional(&dict);
    benchmark("Simplified segmentation", &lines, |s| simple.segment(s));
    benchmark("Traditional segmentation", &lines, |s| trad.segment(s));
    let tables = fs::read_to_string(tables_path).unwrap();
    for line in tables.lines() {
        let mut fields = line.split('\t');
        let tag = fields.next().unwrap();
        let key = fields.next().unwrap();
        match tag {
            "sum" => assert_eq!(dict.frequency_sum, key.parse::<u64>().unwrap()),
            "word" => {
                let mask = fields.next().unwrap();
                let n = fields.next().unwrap();
                let rw = fields.next().unwrap();
                let spelling = fields.next().unwrap();
                for (symbol, system) in [("S", System::Simplified), ("T", System::Traditional)] {
                    if mask == "*" || mask == symbol {
                        assert_eq!(
                            dict.word(key, system),
                            Some(Word {
                                frequency: frequency(n, rw),
                                spelling
                            }),
                            "{line}"
                        );
                    }
                }
            }
            "frequency" => {
                let n = fields.next().unwrap();
                let rw = fields.next().unwrap();
                assert_eq!(
                    dict.frequency(key),
                    (n != "None").then(|| frequency(n, rw)),
                    "{line}"
                );
            }
            "forms" => match fields.next() {
                None => assert!(dict.forms(key).is_none(), "{line}"),
                Some(total) => {
                    let forms = dict.forms(key).unwrap();
                    assert_eq!(forms.total, number(total), "{line}");
                    assert_eq!(forms.protect_accent, fields.next() == Some("1"), "{line}");
                    assert!(forms.variants.eq(variants(fields)), "{line}");
                }
            },
            "readings" => assert!(dict.readings(key).eq(variants(fields)), "{line}"),
            "pair" => assert!(dict.hyphenated(key, fields.next().unwrap()), "{line}"),
            "hyphens" => assert!(
                dict.hyphens(key)
                    .iter()
                    .copied()
                    .eq(fields.map(|s| s.parse::<u8>().unwrap())),
                "{line}"
            ),
            _ => panic!("unknown record {line}"),
        }
    }
    println!("Matched {} SQLite records", tables.lines().count());
}
