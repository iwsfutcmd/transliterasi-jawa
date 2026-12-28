//! Dictionary-based segmentation of Latin readings (segment.py).
mod doubling;
use doubling::Doubling;
mod path;
mod readings;
mod taling;

use crate::{
    Dictionary,
    normalize::{key, letter},
};
use std::borrow::Cow;
use unicode_normalization::{UnicodeNormalization, char::canonical_combining_class};

// Defaults from segment.Settings. Candidate indices count letters while
// the starts array maps those indices to UTF-8 offsets into the input.
const KEEP: u32 = 3;
const MAX_WORD: usize = 24;
const MIN_UNKNOWN: usize = 5;
const UNKNOWN_COST: f64 = 5.0;
const UNKNOWN_LETTER: f64 = 3.0;
const MARKS: &str = "ˆ'‘’ʿ-";
const PREFIXES: &[&str] = &[
    "", "dipun", "kapi", "kami", "di", "ka", "ke", "sa", "pa", "pi", "dak", "tak", "kok",
];
const BOUND: &[&str] = &[
    "ipun", "nipun", "aken", "kaken", "ake", "kake", "ane", "dipun",
];

struct Candidate<'a> {
    start: usize,
    end: usize,
    reading: Cow<'a, str>,
    cost: f64,
    known: bool,
}

fn is_letter(c: char) -> bool {
    !MARKS.contains(c) && canonical_combining_class(c) == 0
}

fn base(c: char) -> char {
    c.nfd().next().unwrap().to_ascii_lowercase()
}

fn splittable(s: &str, i: usize) -> bool {
    let mut before = s[..i]
        .trim_end_matches(|c| MARKS.contains(c))
        .chars()
        .rev()
        .map(base);
    let pair = (before.next(), base(s[i..].chars().next().unwrap()));
    match pair {
        (Some('g'), 'h') => before.next() == Some('n'),
        (Some('d' | 't' | 'k'), 'h') | (Some('n'), 'g' | 'y') | (Some('s'), 'y') => false,
        _ => true,
    }
}

fn runs(text: &str) -> impl Iterator<Item = (usize, &str)> {
    let in_run = |c| letter(c) || ('\u{300}'..='\u{36f}').contains(&c) || MARKS.contains(c);
    let mut chars = text.char_indices().peekable();
    std::iter::from_fn(move || {
        let (start, _) = chars.find(|&(_, c)| in_run(c))?;
        while chars.next_if(|&(_, c)| in_run(c)).is_some() {}
        let end = chars.peek().map_or(text.len(), |&(i, _)| i);
        Some((start, &text[start..end]))
    })
}

/// Select the spelling convention before segmenting the reader's Latin text.
pub struct Segmenter<'a> {
    dict: &'a Dictionary<'a>,
    doubles: Option<Doubling<'a>>,
}

impl<'a> Segmenter<'a> {
    /// Traditional writing does not double consonants at a suffix.
    pub fn traditional(dict: &'a Dictionary<'a>) -> Self {
        Self {
            dict,
            doubles: None,
        }
    }

    /// Simplified suffix folding needs the matching data/jgst_defaults.tsv.
    pub fn simplified(dict: &'a Dictionary<'a>, defaults: &'a str) -> Self {
        Self {
            dict,
            doubles: Some(Doubling::new(dict, defaults)),
        }
    }

    fn hyphenate(&self, mut word: String) -> String {
        if !word.contains('-') {
            let at = self.dict.hyphens(&key(&word));
            if !at.is_empty() {
                let letters: Vec<_> = word
                    .char_indices()
                    .filter_map(|(i, c)| is_letter(c).then_some(i))
                    .collect();
                for &j in at.iter().rev() {
                    if let Some(&i) = letters.get(j as usize) {
                        word.insert(i, '-')
                    }
                }
            }
        }
        word
    }

    fn repeated(&self, a: &str, b: &str) -> bool {
        if a.is_empty() || b.is_empty() {
            return false;
        }
        if a.chars()
            .filter(|&c| c != 'h')
            .eq(b.chars().filter(|&c| c != 'h'))
        {
            return true;
        }
        for prefix in PREFIXES {
            let Some(stem) = a.strip_prefix(prefix) else {
                continue;
            };
            if stem.chars().nth(2).is_none() {
                continue;
            }
            if (!prefix.is_empty() && stem == b && stem.chars().nth(3).is_some())
                || matches!(
                    b.strip_prefix(stem),
                    Some(
                        "e" | "ne" | "an" | "ane" | "ipun" | "nipun" | "ku" | "mu" | "ake" | "aken"
                    )
                )
            {
                return true;
            }
        }
        self.dict.hyphenated(a, b)
            && a.replace(['a', 'i', 'u', 'e', 'o'], "")
                .ends_with(&b.replace(['a', 'i', 'u', 'e', 'o'], ""))
    }

    fn run(&self, run: &str) -> String {
        let respell = |s: &str| taling::respell(self.dict, s);
        if self
            .dict
            .frequency(&key(run))
            .is_some_and(|e| e.count >= KEEP)
        {
            let known = self.known(run);
            return self.hyphenate(respell(known.as_ref().map_or(run, |(s, _)| s)));
        }
        let mut starts = Vec::new();
        let mut bases = Vec::new();
        for (i, c) in run.char_indices().filter(|&(_, c)| is_letter(c)) {
            starts.push(i);
            bases.push(base(c));
        }
        let n = starts.len();
        if n < 3 {
            return respell(run);
        }
        starts.push(run.len());
        let mut loose = vec![false; n + 1];
        let mut can = vec![true; n + 1];
        for i in 1..n {
            can[i] = splittable(run, starts[i]);
        }
        let mut words = Vec::new();
        for a in 0..n {
            if !can[a] {
                continue;
            }
            let silent = a > 0
                && run[starts[a]..].starts_with(['h', 'H'])
                && a + 1 < n
                && "aeiou".contains(bases[a + 1]);
            loose[a] = silent && "aeiou".contains(bases[a - 1]);
            for b in a + 1..=n.min(a + MAX_WORD) {
                if !can[b] {
                    continue;
                }
                let piece = &run[starts[a]..starts[b]];
                let mut best = self.known(piece);
                if silent
                    && let Some(other) = self.known(&run[starts[a + 1]..starts[b]])
                    && best.as_ref().is_none_or(|v| other.1 < v.1)
                {
                    best = Some(other)
                }
                let unknown = UNKNOWN_COST + UNKNOWN_LETTER * (b - a) as f64;
                if (b - a >= MIN_UNKNOWN || (a == 0 && b == n))
                    && best.as_ref().is_none_or(|v| unknown < v.1)
                {
                    words.push(Candidate {
                        start: a,
                        end: b,
                        reading: piece.into(),
                        cost: unknown,
                        known: false,
                    });
                } else if let Some((reading, cost)) = best {
                    words.push(Candidate {
                        start: a,
                        end: b,
                        reading,
                        cost,
                        known: true,
                    });
                }
            }
        }
        let groups = path::groups(&words, &loose);
        if groups.is_empty() {
            return respell(run);
        }
        let mut result = String::from(&run[..starts[0]]);
        for (i, group) in groups.iter().enumerate() {
            let first = group[0];
            let last = group.last().unwrap();
            let mut word = if group.len() == 1 {
                let s = respell(&first.reading);
                if first.known { self.hyphenate(s) } else { s }
            } else if let Ok(index) =
                words.binary_search_by_key(&(first.start, last.end), |w| (w.start, w.end))
                && words[index].known
            {
                // The uncertain group itself can be a single attested word.
                self.hyphenate(respell(&words[index].reading))
            } else {
                // Keep the original letters at uncertain boundaries. A fold
                // chosen under one division might be wrong under another.
                group
                    .iter()
                    .map(|w| respell(&run[starts[w.start]..starts[w.end]]))
                    .collect()
            };
            if i == 0 && groups.len() > 1 {
                word.truncate(word.trim_end_matches('ˆ').len());
            } else if i > 0 {
                result.push(' ');
                if let Some(rest) = word.strip_prefix('ˆ') {
                    let mut chars = rest.chars();
                    if let Some(c) = chars.next() {
                        result.extend(c.to_uppercase())
                    }
                    word = chars.as_str().to_owned();
                }
            }
            result.push_str(&word);
        }
        result
    }

    /// Segment runs in a document and hyphenate repeated words separated by one space.
    pub fn segment(&self, text: &str) -> String {
        let mut spaced = String::new();
        let mut last = 0;
        for (start, run) in runs(text) {
            spaced.push_str(&text[last..start]);
            spaced.push_str(&self.run(run));
            last = start + run.len();
        }
        spaced.push_str(&text[last..]);
        let mut result = String::with_capacity(spaced.len());
        let mut previous = "";
        last = 0;
        for (start, run) in runs(&spaced) {
            let gap = &spaced[last..start];
            if gap == " " && self.repeated(&key(previous), &key(run)) {
                result.push('-')
            } else {
                result.push_str(gap)
            }
            result.push_str(run);
            last = start + run.len();
            previous = run;
        }
        result.push_str(&spaced[last..]);
        result
    }
}
