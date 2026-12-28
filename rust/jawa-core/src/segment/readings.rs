//! Alternative readings of glides, silent ha, and consonants at suffixes.
use super::{BOUND, PREFIXES, Segmenter};
use crate::normalize::key;
use std::borrow::Cow;

fn vowel(c: char) -> bool {
    "aeiouéè".contains(c)
}

fn unwritten(s: &str) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    let mut prev = ' ';
    let mut it = s.char_indices().peekable();
    while let Some((i, c)) = it.next() {
        let ch = c.to_ascii_lowercase();
        if i == 0 && ch == 'a' {
            let mut tail = s[1..].chars().map(|c| c.to_ascii_lowercase()).peekable();
            let nasal = match tail.next() {
                Some('m') => true,
                Some('n') => {
                    tail.next_if(|c| matches!(c, 'g' | 'y'));
                    true
                }
                _ => false,
            };
            if nasal && tail.next().is_some_and(|c| "bcdfgjklpqstvz".contains(c)) {
                out.push((0, 1))
            }
        } else if (ch == 'h' && vowel(prev)
            || ch == 'y' && "ieéè".contains(prev)
            || ch == 'w' && "uo".contains(prev))
            && it
                .peek()
                .is_some_and(|&(_, next)| vowel(next.to_lowercase().next().unwrap()))
        {
            out.push((i, i + 1));
        }
        if out.len() == 4 {
            break;
        }
        prev = c.to_lowercase().next().unwrap();
    }
    out
}

fn doubled(s: &str) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    let mut end = 0;
    for (i, c) in s.char_indices() {
        if i < end || !"bcdfghjklmnpqrstvwxyz".contains(c.to_ascii_lowercase()) {
            continue;
        }
        let rest = &s[i..];
        for n in [2, 1] {
            let Some(pair) = rest.get(..2 * n).filter(|p| p.is_ascii()) else {
                continue;
            };
            let (a, b) = pair.split_at(n);
            if a.eq_ignore_ascii_case(b)
                && (n == 1
                    || ["ng", "ny", "dh", "th"]
                        .iter()
                        .any(|d| d.eq_ignore_ascii_case(a)))
                && rest[2 * n..]
                    .chars()
                    .next()
                    .is_some_and(|c| vowel(c.to_lowercase().next().unwrap()))
            {
                end = i + 2 * n;
                out.push((i + n, end));
                break;
            }
        }
        if out.len() == 3 {
            break;
        }
    }
    out
}

fn alternatives<'a>(
    piece: &'a str,
    places: &'a [(usize, usize)],
) -> impl Iterator<Item = String> + 'a {
    (1..1 << places.len()).map(move |mask: usize| {
        let mut s = String::with_capacity(piece.len());
        let mut last = 0;
        for (i, &(start, end)) in places.iter().enumerate() {
            if mask & (1 << i) != 0 {
                s.push_str(&piece[last..start]);
                last = end;
            }
        }
        s.push_str(&piece[last..]);
        s
    })
}

const SUFFIXES: &[&str] = &[
    "nipun", "ipun", "kaken", "aken", "kake", "ake", "ana", "ane", "ne", "na", "ni", "an", "ku",
    "mu", "e", "a", "i",
];

impl Segmenter<'_> {
    fn entry_cost(&self, k: &str, stem: bool) -> Option<f64> {
        let e = self.dict.frequency(k)?;
        if (stem || !e.reference) && e.count < 20 || !e.reference && k.chars().count() < 4 {
            return None;
        }
        Some(
            -(f64::from(e.count) / self.dict.frequency_sum as f64).ln()
                + if e.reference { 0.0 } else { 4.0 },
        )
    }

    fn stem_cost(&self, body: &str, depth: u8, affixes: u8, best: &mut Option<f64>) {
        if body.chars().nth(2).is_none() {
            return;
        }
        if affixes > 0
            && let Some(cost) = self.entry_cost(body, true)
        {
            let cost = cost + f64::from(affixes) * 5.0;
            if best.is_none_or(|v| cost < v) {
                *best = Some(cost)
            }
        }
        if depth > 0 {
            for suffix in SUFFIXES {
                if let Some(stem) = body.strip_suffix(suffix) {
                    self.stem_cost(stem, depth - 1, affixes + 1, best)
                }
            }
        }
    }

    fn word_cost(&self, k: &str) -> Option<f64> {
        if (k.chars().nth(2).is_none() && !matches!(k, "ya" | "yo" | "lo" | "bu" | "ta" | "to"))
            || BOUND.contains(&k)
        {
            return None;
        }
        let mut best = self.entry_cost(k, false);
        for &p in PREFIXES {
            if let Some(body) = k.strip_prefix(p) {
                self.stem_cost(body, 2, u8::from(!p.is_empty()), &mut best)
            }
        }
        best
    }

    pub(super) fn known<'s>(&self, piece: &'s str) -> Option<(Cow<'s, str>, f64)> {
        let original = key(piece);
        let mut best = self.word_cost(&original).map(|c| (Cow::Borrowed(piece), c));
        for v in alternatives(piece, &unwritten(piece)) {
            let k = key(&v);
            if !BOUND.contains(&k.as_str())
                && let Some(c) = self.entry_cost(&k, false)
                && best.as_ref().is_none_or(|(_, cost)| c < *cost)
            {
                best = Some((Cow::Owned(v), c))
            }
        }
        if let Some(doubles) = &self.doubles {
            for v in alternatives(piece, &doubled(piece)) {
                // Only pay for morphology if the folded word could win.
                if let Some(c) = self.word_cost(&key(&v))
                    && best.as_ref().is_none_or(|(_, cost)| c + 1.0 < *cost)
                    && doubles.accepts(&v, &original)
                {
                    best = Some((Cow::Owned(v), c + 1.0))
                }
            }
        }
        best
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn alternatives_in_reference_order() {
        let s = "gambarranné";
        assert_eq!(
            alternatives(s, &doubled(s)).collect::<Vec<_>>(),
            ["gambaranné", "gambarrané", "gambarané"]
        );
        let s = "diyanggep";
        assert_eq!(
            alternatives(s, &unwritten(s)).collect::<Vec<_>>(),
            ["dianggep"]
        );
    }
}
