//! Simplified suffix doubling (andhahan.py). A candidate can lose a
//! consonant only if the writer would put it back in exactly that position.
use crate::{Dictionary, normalize::key};
use std::collections::HashMap;
use unicode_normalization::UnicodeNormalization;

mod evidence;
const PREFIXES: &[&str] = &[
    "dipun", "kapi", "kami", "pri", "dak", "tak", "kok", "ing", "sak", "di", "ka", "ke", "ko",
    "sa", "se", "pa", "pi", "a", "",
];
const NASAL: &[(&str, &str)] = &[
    ("ny", "s"),
    ("ny", "c"),
    ("ng", "k"),
    ("ng", ""),
    ("m", "p"),
    ("m", "w"),
    ("n", "t"),
    ("mb", "b"),
    ("nd", "d"),
    ("ng", "g"),
];
const DIGRAPHS: &[&str] = &["ng", "ny", "dh", "th"];
const FIRST: &[&str] = &["an", "en", ""];
const SECOND: &[&str] = &[
    "nipun", "ipun", "aken", "ake", "ana", "ane", "ea", "ne", "ni", "a", "e", "i", "",
];
const VOWELS: &str = "aiueo";
type Edit = (usize, String);

pub(super) struct Doubling<'a> {
    dict: &'a Dictionary<'a>,
    defaults: HashMap<&'a str, &'a str>,
}

#[derive(Debug)]
struct Analysis<'a> {
    prefix: &'a str,
    root: String,
    written: &'a str,
    first: &'static str,
    second: &'static str,
}

impl Analysis<'_> {
    fn at(&self) -> usize {
        self.prefix.len() + self.written.len()
    }
}

fn vowel(b: u8) -> bool {
    VOWELS.as_bytes().contains(&b)
}

fn syllables(s: &str) -> usize {
    s.bytes().filter(|&b| vowel(b)).count()
}

fn ends_vowel(s: &str) -> bool {
    s.ends_with(|c| VOWELS.contains(c))
}

fn raised(s: &str) -> String {
    if let Some(r) = s.strip_suffix('e') {
        format!("{r}i")
    } else if let Some(r) = s.strip_suffix('o') {
        format!("{r}u")
    } else {
        s.to_owned()
    }
}

impl<'a> Doubling<'a> {
    pub(super) fn new(dict: &'a Dictionary<'a>, defaults: &'a str) -> Self {
        let defaults = defaults
            .lines()
            .filter_map(|line| line.split_once('\t'))
            .collect();
        Self { dict, defaults }
    }

    fn reference(&self, k: &str) -> bool {
        self.dict
            .forms(k)
            .is_some_and(|s| s.variants.clone().any(|v| v.reference))
    }

    fn total(&self, k: &str) -> u32 {
        self.dict.forms(k).map_or(0, |s| s.total)
    }

    fn root(&self, k: &str) -> bool {
        syllables(k) >= 2 && self.total(k) >= 20 && self.reference(k)
    }

    fn known(&self, k: &str) -> bool {
        self.dict.forms(k).is_some_and(|s| s.known())
    }

    fn unreduced(&self, k: &str) -> bool {
        self.total(k) >= 5 || self.reference(k)
    }

    fn nasal(&self, k: &str) -> bool {
        NASAL.iter().any(|(p, c)| {
            k.strip_prefix(p)
                .is_some_and(|rest| self.root(&format!("{c}{rest}")))
        })
    }

    // Preserve generation order. A longer root supersedes an earlier
    // analysis, but two roots of equal length do not exchange priority.
    fn analyses<'s>(&self, k: &'s str) -> Vec<Analysis<'s>> {
        let mut out = Vec::new();

        for &first in FIRST {
            for &second in SECOND {
                let Some(body) = k.strip_suffix(second).and_then(|s| s.strip_suffix(first)) else {
                    continue;
                };
                if body == k || body.is_empty() {
                    continue;
                }
                let mut add = |prefix: &'s str, root: String, written: &'s str| {
                    if !root.is_empty() {
                        out.push(Analysis {
                            prefix,
                            root,
                            written,
                            first,
                            second,
                        });
                    }
                };
                for &p in PREFIXES {
                    let Some(w) = body.strip_prefix(p) else {
                        continue;
                    };
                    add(p, w.into(), w);
                    if first.is_empty()
                        && matches!(second, "e" | "ipun")
                        && w.starts_with('w')
                        && self.reference(w)
                        && self.total(w) >= 20
                    {
                        add(p, format!("u{w}"), w)
                    }
                    if !p.is_empty()
                        && w.len() > 1
                        && matches!(w.as_bytes()[1], b'r' | b'l')
                        && !vowel(w.as_bytes()[0])
                    {
                        let full = format!("{}e{}", &w[..1], &w[1..]);
                        if self.unreduced(&format!("{p}{full}{first}{second}")) {
                            add(p, full, w)
                        }
                    }
                }
                for p in ["sa", "se", "pa", "pe"] {
                    if body.starts_with(&p[..1])
                        && body[1..].starts_with(['r', 'l'])
                        && self.unreduced(&format!("{p}{}", &k[1..]))
                    {
                        add(&body[..1], body[1..].into(), &body[1..])
                    }
                }
                // Dwipurwa (the reduplicated first consonant followed by e).
                for c in DIGRAPHS.iter().copied().chain([&body[..1]]) {
                    if body.starts_with(c)
                        && body[c.len()..]
                            .strip_prefix('e')
                            .is_some_and(|r| r.starts_with(c))
                        && !ends_vowel(c)
                        && !matches!(c, "m" | "n" | "ny" | "ng")
                        && !self.reference(body)
                    {
                        let inner = FIRST.iter().any(|f| {
                            SECOND.iter().any(|s| {
                                k.strip_suffix(s)
                                    .and_then(|r| r.strip_suffix(f))
                                    .is_some_and(|w| w.len() < body.len() && self.total(w) >= 20)
                            })
                        });
                        if !inner {
                            let (p, w) = body.split_at(c.len() + 1);
                            add(p, w.into(), w)
                        }
                    }
                }
                if body.starts_with("kuw") {
                    add("ku", body[2..].into(), &body[2..])
                }
                if body.starts_with('k')
                    && body.len() > 1
                    && vowel(body.as_bytes()[1])
                    && (self.reference(k) || self.total(k) < 20)
                {
                    let w = &body[1..];
                    add("k", w.into(), w);
                    let alt = match &w[..1] {
                        "e" => "i",
                        "o" => "u",
                        _ => "",
                    };
                    if !alt.is_empty() {
                        add("k", format!("{alt}{}", &w[1..]), w)
                    }
                }
                if body.len() >= 3
                    && matches!(&body[1..3], "in" | "um")
                    && !vowel(body.as_bytes()[0])
                {
                    add("", format!("{}{}", &body[..1], &body[3..]), body)
                }
                for pa in ["", "pa", "pe"] {
                    if !pa.is_empty() && first.is_empty() {
                        continue;
                    }
                    let Some(stem) = body.strip_prefix(pa) else {
                        continue;
                    };
                    for &(p, c) in NASAL {
                        if let Some(w) = stem.strip_prefix(p) {
                            add(&body[..pa.len() + p.len()], format!("{c}{w}"), w)
                        }
                    }
                }
            }
        }
        out
    }

    fn circumfix(&self, p: &str, r: &str) -> bool {
        matches!(p, "ka" | "ke" | "k")
            && r.ends_with("an")
            && r.len() >= 4
            && !vowel(r.as_bytes()[r.len() - 3])
            && self.root(&r[..r.len() - 1])
            && self.unreduced(&format!("{p}{r}"))
    }

    // Choose the longest attested root. A second suffix can double
    // another consonant inside that root (gambar-an-é). The recursion
    // always removes a nonempty suffix.
    fn rules(&self, k: &str, analyses: &[Analysis]) -> Option<Vec<Edit>> {
        // A vowel-final root before -kaké may also be spelled with
        // a raised vowel in the dictionary. Prefer an attested k-final
        // root when one exists.
        let mut vowel_root = None;
        for a in analyses {
            if matches!(a.second, "ake" | "aken")
                && a.first.is_empty()
                && let Some(stem) = a.root.strip_suffix('k')
                && ends_vowel(stem)
                && (self.root(stem) || self.root(&raised(stem)))
                && vowel_root.is_none_or(|(len, _)| stem.len() > len)
            {
                vowel_root = Some((stem.len(), a.at()))
            }
        }
        let mut best = None;
        let mut longest = 0;
        for a in analyses {
            let r = &a.root;
            let (p, f, s) = (a.prefix, a.first, a.second);
            if r.len() <= longest {
                continue;
            }
            let root = self.root(r);
            let circumfix =
                !root && self.circumfix(p, r) && f != "an" && (!f.is_empty() || s != "a");
            let rare = matches!(s, "aken" | "ake" | "ipun")
                && f.is_empty()
                && vowel_root.is_none()
                && self.reference(r)
                && self.total(r) > 0
                && syllables(r) >= 2;
            if !(root || circumfix || rare) {
                continue;
            }
            if f.is_empty()
                && matches!(s, "e" | "ipun")
                && !circumfix
                && let Some(short) = r.strip_suffix('n')
                && ends_vowel(short)
                && self.root(short)
                && self.total(short) > self.total(r)
            {
                continue;
            }
            if s == "a"
                && (f == "an"
                    || f.is_empty() && r.strip_suffix("an").is_some_and(|short| self.root(short)))
            {
                continue;
            }
            let suffix = &k[a.at()..];
            let last = DIGRAPHS
                .iter()
                .copied()
                .find(|d| r.ends_with(d))
                .unwrap_or(&r[r.len() - 1..]);
            if matches!(suffix, "a" | "i")
                && !ends_vowel(last)
                && self.reference(k)
                && (suffix == "a" || matches!(p, "k" | "ku") || p.is_empty() && a.written == r)
            {
                continue;
            }
            if !vowel(suffix.as_bytes()[0]) && (!ends_vowel(last) || !f.is_empty()) {
                continue;
            }
            let mut edits = Vec::new();
            if matches!(p, "pi" | "pri") && vowel(r.as_bytes()[0]) {
                edits.push((p.len(), "h".into()))
            }
            if a.written == r
                && !circumfix
                && let Some(nested) = self.rules(r, &self.analyses(r))
            {
                edits.extend(nested.into_iter().map(|(i, c)| (p.len() + i, c)))
            }
            if suffix == "ni" && (!p.is_empty() || self.nasal(r)) {
                edits.push((a.at() + 1, "n".into()))
            }
            if !ends_vowel(last) && vowel(suffix.as_bytes()[0]) {
                edits.push((a.at(), last.into()))
            } else if suffix == "a"
                && (last == "a" || ["yi", "ye", "wu", "wo"].iter().any(|s| r.ends_with(s)))
            {
                edits.push((a.at(), "h".into()))
            }
            if !f.is_empty() && s.as_bytes().first().is_some_and(|b| vowel(*b)) {
                edits.push((a.at() + f.len(), "n".into()))
            }
            best = Some(edits);
            longest = r.len();
        }
        if best.is_some() {
            return best;
        }
        if let Some((_, at)) = vowel_root {
            return Some(vec![(at, "k".into())]);
        }
        for p in ["pri", "pi"] {
            if let Some(r) = k.strip_prefix(p)
                && self.root(r)
                && vowel(r.as_bytes()[0])
            {
                return Some(vec![(p.len(), "h".into())]);
            }
        }
        // -nan, -nana and -ni can result from vowel-final roots.
        for (ending, suffix) in [("nan", "an"), ("nana", "a"), ("ni", "a")] {
            let Some(stem) = k.strip_suffix(ending) else {
                continue;
            };
            for a in self.analyses(&format!("{stem}{suffix}")) {
                if match ending {
                    "nan" => {
                        a.first != "an"
                            || !a.second.is_empty()
                            || a.prefix.is_empty() && a.written == a.root
                    }
                    "nana" => {
                        !a.first.is_empty()
                            || a.second != "a"
                            || matches!(a.prefix, "dak" | "tak" | "kok" | "ko")
                    }
                    _ => a.prefix.is_empty() || !a.first.is_empty() || a.second != "a",
                } {
                    continue;
                }
                if ends_vowel(&a.root) && (self.root(&a.root) || self.root(&raised(&a.root))) {
                    return Some(vec![(stem.len() + 1, "n".into())]);
                }
            }
        }
        if k.len() >= 5
            && ["wua", "woa", "yia", "yea"].iter().any(|s| k.ends_with(s))
            && syllables(k) >= 3
        {
            return Some(vec![(k.len() - 1, "h".into())]);
        }
        None
    }

    fn allowed(&self, k: &str, at: usize, c: &str) -> bool {
        let (stem, suffix) = k.split_at(at);
        if matches!(c, "h" | "y" | "w") && ends_vowel(stem) {
            return true;
        }
        if c == "n"
            && matches!(suffix, "e" | "ipun")
            && let Some(r) = stem.strip_suffix('n')
            && ends_vowel(r)
            && self.known(r)
            && (!self.root(stem) || self.root(r))
        {
            return false;
        }
        if suffix.starts_with("an")
            && ["ne", "nipun"].iter().any(|e| {
                k.strip_suffix(e)
                    .is_some_and(|r| ends_vowel(r) && self.known(r))
            })
        {
            return false;
        }
        FIRST.iter().any(|f| {
            matches!(
                suffix.strip_prefix(f),
                Some("" | "a" | "e" | "i" | "ipun" | "aken" | "ake" | "ana" | "ane" | "ea")
            )
        })
    }

    pub(super) fn accepts(&self, word: &str, original: &str) -> bool {
        let k = key(word);
        // Below, suffix positions are byte indices into a folded PUJL
        // key. Leave non-PUJL keys intact instead of guessing a fold.
        if !k.is_ascii()
            || k.len() < 4
            || word
                .nfc()
                .filter(|c| !key(&c.to_string()).is_empty())
                .count()
                != k.len()
        {
            return false;
        }
        let analyses = self.analyses(&k);
        let ruled = if word.starts_with(char::is_uppercase) {
            None
        } else {
            self.rules(&k, &analyses)
        };
        let (total, counts) = self.counts(&k);
        let mut edits = Vec::new();
        // Corpus evidence can veto a speculative -a or -i, except
        // for a well-supported prefix or the n of a prefixed -ni.
        for (at, c) in ruled.iter().flatten() {
            if !self.allowed(&k, *at, c) {
                continue;
            }
            if matches!(&k[*at..], "a" | "i")
                && total >= 10
                && !counts.contains_key(&(*at, c.clone()))
            {
                let prefix = analyses.iter().any(|a| {
                    !a.prefix.is_empty()
                        && !NASAL.iter().any(|(n, _)| *n == a.prefix)
                        && a.at() == *at
                        && self.root(&a.root)
                });
                let ni = k.ends_with("ni")
                    && c == "n"
                    && analyses.iter().any(|a| {
                        a.first.is_empty()
                            && self.root(&a.root)
                            && (!a.prefix.is_empty() || self.nasal(&a.root))
                            && (a.second == "ni" && ends_vowel(&a.root)
                                || a.second == "i" && a.root.ends_with('n'))
                    });
                if !prefix && !ni {
                    continue;
                }
            }
            edits.push((*at, c.clone()));
        }
        for ((at, c), count) in counts {
            if count < 3
                || count * 3 < total
                || !self.allowed(&k, at, &c)
                || edits.iter().any(|(i, _)| *i == at)
            {
                continue;
            }
            if ends_vowel(&k[..at])
                || ruled.is_none()
                    && PREFIXES.iter().any(|p| {
                        k[..at]
                            .strip_prefix(p)
                            .is_some_and(|r| self.known(r) && syllables(r) >= 2)
                    })
            {
                edits.push((at, c))
            }
        }
        edits.sort();
        let mut written = k;
        for (at, c) in edits.into_iter().rev() {
            written.insert_str(at, &c)
        }
        written == original
    }
}
