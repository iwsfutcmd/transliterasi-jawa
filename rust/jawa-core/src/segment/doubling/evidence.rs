//! Count consistent insertions in the dictionary's ordered JGST readings.
use super::{DIGRAPHS, Doubling, Edit, ends_vowel, vowel};
use std::collections::BTreeMap;
use unicode_normalization::{UnicodeNormalization, char::canonical_combining_class};

fn fold(s: &str) -> String {
    let mut parts: Vec<String> = Vec::new();
    for c in s.to_lowercase().nfd() {
        if let Some(t) = parts.last_mut()
            && (canonical_combining_class(c) != 0
                || c == 'h' && matches!(t.as_str(), "t" | "d" | "t\u{323}" | "d\u{323}"))
        {
            t.push(c)
        } else {
            parts.push(c.to_string())
        }
    }
    let mut out = String::new();
    for t in parts {
        match t.as_str() {
            "d\u{323}" => out.push_str("dh"),
            "t\u{323}" => out.push_str("th"),
            "ŋ" | "n\u{307}" => out.push_str("ng"),
            "n\u{303}" => {
                if out.ends_with('j') {
                    out.pop();
                }
                out.push_str("ny")
            }
            "o\u{308}" => out.push_str("eu"),
            "r\u{323}" => out.push_str("re"),
            "l\u{323}" => out.push_str("le"),
            "r\u{323}\u{304}" => out.push_str("reu"),
            "l\u{323}\u{304}" => out.push_str("leu"),
            _ => out.extend(t.chars().filter(|&c| canonical_combining_class(c) == 0)),
        }
    }
    out
}

fn insertions(k: &str, mut found: &str) -> Option<Vec<Edit>> {
    if !found.is_ascii() {
        return None;
    }
    let mut i = 0;
    let mut edits = Vec::new();
    while !found.is_empty() {
        let c = &found[..1];
        if k[i..].starts_with(c) {
            i += 1;
            found = &found[1..];
            continue;
        }
        let stem = &k[..i];
        if !k.as_bytes().get(i).is_some_and(|&b| vowel(b)) {
            return None;
        }
        let extra = DIGRAPHS
            .iter()
            .copied()
            .find(|d| found.starts_with(d) && stem.ends_with(d))
            .unwrap_or(c);
        if !(stem.ends_with(extra) && !ends_vowel(extra)
            || matches!(extra, "h" | "y" | "w") && ends_vowel(stem))
        {
            return None;
        }
        edits.push((i, extra.to_owned()));
        found = &found[extra.len()..];
    }
    (i == k.len()).then_some(edits)
}

impl Doubling<'_> {
    pub(super) fn counts(&self, k: &str) -> (u64, BTreeMap<Edit, u64>) {
        let mut counts = BTreeMap::new();
        let mut total = 0;
        let initial = match self.defaults.get(k) {
            None => false,
            Some(s) if s.strip_prefix('h') == Some(k) => true,
            _ => return (0, counts),
        };
        for v in self.dict.readings(k) {
            let s = fold(v.text);
            let f = if initial {
                s.strip_prefix('h').unwrap_or(&s)
            } else {
                &s
            };
            if let Some(mut edits) = insertions(k, f) {
                total += u64::from(v.count);
                edits.dedup();
                for edit in edits {
                    *counts.entry(edit).or_default() += u64::from(v.count);
                }
            }
        }
        (total, counts)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn jgst_letters_and_marks() {
        assert_eq!(fold("Ṅlakonni"), "nglakonni");
        assert_eq!(fold("lampaḥhé"), "lampahhe");
        assert_eq!(fold("ñjñḍṭ"), "nynydhth");
    }

    #[test]
    fn only_insertions_can_support_a_fold() {
        assert_eq!(
            insertions("tulisan", "tulissan"),
            Some(vec![(5, "s".into())])
        );
        assert_eq!(insertions("nganggo", "nganggo"), Some(vec![]));
        assert_eq!(
            insertions("diarani", "diyarani"),
            Some(vec![(2, "y".into())])
        );
        assert_eq!(insertions("tulisan", "tuliss"), None);
        assert_eq!(insertions("kanca", "kunci"), None);
    }
}
