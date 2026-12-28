//! Default PUJL normalization. Keep the decisions in sync with Python's normalize.py.
use crate::{Dictionary, Forms};
use unicode_general_category::{GeneralCategory as G, get_general_category};
use unicode_normalization::{UnicodeNormalization, char::canonical_combining_class};

const SUFFIXES: &[(&str, &str)] = &[
    ("nipun", "nipun"),
    ("kaken", "kaken"),
    ("ipun", "ipun"),
    ("aken", "aken"),
    ("kake", "kaké"),
    ("ake", "aké"),
    ("ane", "ané"),
    ("ana", "ana"),
    ("ono", "ana"),
    ("ne", "né"),
    ("na", "na"),
    ("no", "na"),
    ("ni", "ni"),
    ("an", "an"),
    ("ku", "ku"),
    ("mu", "mu"),
    ("e", "é"),
    ("a", "a"),
    ("o", "a"),
    ("i", "i"),
];

pub(crate) fn letter(c: char) -> bool {
    if c.is_ascii() {
        return c.is_ascii_alphabetic();
    }
    matches!(
        get_general_category(c),
        G::UppercaseLetter
            | G::LowercaseLetter
            | G::TitlecaseLetter
            | G::ModifierLetter
            | G::OtherLetter
            | G::LetterNumber
            | G::OtherNumber
    )
}

// Yield byte positions into the cleaned input, keeping apostrophes between letters.
fn words(text: &str) -> impl Iterator<Item = (usize, &str)> {
    let mut chars = text.char_indices().peekable();
    std::iter::from_fn(move || {
        let (start, _) = chars.find(|&(_, c)| letter(c))?;
        while let Some(&(i, c)) = chars.peek() {
            if letter(c)
                || ('\u{300}'..='\u{36f}').contains(&c)
                || (matches!(c, '\'' | '’' | 'ʼ') && text[i + c.len_utf8()..].starts_with(letter))
            {
                chars.next();
            } else {
                break;
            }
        }
        let end = chars.peek().map_or(text.len(), |&(at, _)| at);
        Some((start, &text[start..end]))
    })
}

pub(crate) fn key(word: &str) -> String {
    if word.is_ascii() {
        return word.replace(['-', '\''], "").to_ascii_lowercase();
    }
    word.replace(['ˆ', '\'', '‘', '’', 'ʼ', 'ʿ', '-'], "")
        .to_lowercase()
        .nfd()
        .filter(|&c| canonical_combining_class(c) == 0)
        .collect()
}

pub(crate) fn pujl(s: &str) -> bool {
    !s.is_empty()
        && s.chars()
            .all(|c| c.is_ascii_lowercase() || matches!(c, 'é' | 'è' | '\'' | '-'))
}

impl<'a> Forms<'a> {
    pub(crate) fn known(&self) -> bool {
        self.total >= 20 || self.variants.clone().any(|v| v.reference)
    }

    pub(crate) fn best(&self) -> Option<&'a str> {
        let (mut plain, mut accented) = (None, None);
        let mut only_reference = None;
        let mut references = 0;
        for v in self.variants.clone() {
            if v.reference {
                only_reference = Some(v.text);
                references += 1;
            }
            if !pujl(v.text) {
                continue;
            }
            if plain.is_none() && !v.text.contains(['é', 'è']) {
                plain = Some((v.text, v.count));
            } else if accented.is_none_or(|(_, count)| v.count > count) {
                accented = Some((v.text, v.count));
            }
        }
        let count = plain.map_or(0, |(_, n)| n);
        if let Some((text, n)) = accented
            && n > 0
            && u64::from(n) * 10 >= u64::from(count) * 3
        {
            return Some(text);
        }
        if count > 0 {
            plain.map(|(s, _)| s)
        } else if references == 1 {
            only_reference
        } else {
            None
        }
    }
}

fn historical(k: &str) -> bool {
    k.contains("dj") || k.contains("tj") || k.contains("oe")
}

fn modern(k: &str) -> Vec<String> {
    let word = k
        .replace("nj", "ny")
        .replace("sj", "sy")
        .replace("ch", "kh")
        .replace("oe", "u");
    // Only the last four choices can vary among the first 16 results.
    // Avoid repeatedly copying a growing prefix on long runs of dj or tj.
    let mut choices = word.matches("dj").count() + word.matches("tj").count();
    let mut chars = word.chars().peekable();
    let mut variants = vec![String::new()];
    while let Some(c) = chars.next() {
        if matches!(c, 'd' | 't') && chars.next_if_eq(&'j').is_some() {
            let (first, second) = if c == 'd' { ("j", "dy") } else { ("c", "ty") };
            choices -= 1;
            if choices >= 4 {
                variants[0].push_str(first);
                continue;
            }
            variants = variants
                .into_iter()
                .flat_map(|s| [s.clone() + first, s + second])
                .collect();
        } else {
            for v in &mut variants {
                v.push(if c == 'j' { 'y' } else { c });
            }
        }
    }
    variants
}

fn last_vowel(s: &str) -> Option<usize> {
    s.rfind(['a', 'i', 'u', 'e', 'o'])
}

fn final_a(k: &str) -> Vec<String> {
    let Some(body) = k.strip_suffix('o') else {
        return vec![];
    };
    if body.is_empty() || body.ends_with(['a', 'i', 'u', 'e', 'o']) {
        return vec![];
    }
    let mut stem = format!("{body}a");
    let mut result = vec![stem.clone()];
    if let Some(pos) = last_vowel(body)
        && body[pos..].starts_with('o')
    {
        stem.replace_range(pos..pos + 1, "a");
        result.push(stem);
    }
    result
}

fn recase(mut s: String, written: &str) -> String {
    if written.chars().nth(1).is_some()
        && written.chars().any(char::is_uppercase)
        && !written
            .chars()
            .any(|c| c.is_lowercase() || get_general_category(c) == G::TitlecaseLetter)
    {
        return s.to_uppercase();
    }
    if written.starts_with(char::is_uppercase)
        && let Some(first) = s.chars().next()
    {
        s.replace_range(..first.len_utf8(), &first.to_uppercase().to_string());
    }
    s
}

type Spelling = (String, String); // written form, lookup key

impl Dictionary<'_> {
    fn letters(&self, k: &str, old: bool, name: bool) -> String {
        let variants = if old || historical(k) {
            modern(k)
        } else {
            final_a(k)
        };
        if variants.is_empty() {
            return k.to_owned();
        }
        let mut found = Vec::new();
        for v in variants {
            if let Some(s) = self.forms(&v)
                && s.known()
                && (!name || s.variants.clone().any(|w| w.reference))
            {
                found.push((s.total, v));
            }
        }
        found.sort_unstable();
        let Some((count, best)) = found.pop() else {
            return k.to_owned();
        };
        let own = self.forms(k).map_or(0, |s| s.total);
        if u64::from(count) < 20 * u64::from(own.max(1))
            || found
                .last()
                .is_some_and(|(rival, _)| u64::from(count) < 5 * u64::from(*rival))
        {
            return k.to_owned();
        }
        best
    }

    fn with_suffix(&self, k: &str, capital: bool, modernized: bool) -> Option<Spelling> {
        for &(suffix, standard) in SUFFIXES {
            let Some(stem) = k.strip_suffix(suffix) else {
                continue;
            };
            if stem.chars().take(3).count() < 3 {
                continue;
            }
            let root = if modernized {
                stem.to_owned()
            } else {
                self.letters(stem, false, capital)
            };
            let Some(s) = self.forms(&root).filter(Forms::known) else {
                continue;
            };
            let whole = format!("{}{}", root, key(standard));
            let last_o = last_vowel(stem).is_some_and(|i| stem[i..].starts_with('o'));
            if suffix.ends_with('o')
                && (capital || last_o)
                && !self.forms(&whole).is_some_and(|w| w.known())
            {
                continue;
            }
            return Some((s.best().unwrap_or(&root).to_owned() + standard, whole));
        }
        None
    }

    fn spell(&self, k: &str, old: bool, name: bool, capital: bool) -> Option<Spelling> {
        let new = self.letters(k, old, name || capital);
        if let Some(s) = self.forms(&new)
            && (s.known() || new != k)
        {
            return Some((s.best().unwrap_or(&new).to_owned(), new));
        }
        if name {
            return None;
        }
        if !old && !historical(k) {
            return self.with_suffix(k, capital, false);
        }
        let variants = modern(k);
        let attested: Vec<_> = variants
            .iter()
            .filter(|v| self.forms(v).is_some_and(|w| w.known()))
            .collect();
        if attested.len() > 1 {
            let preferred = self.letters(k, old, false);
            return if preferred != k {
                self.with_suffix(&preferred, capital, true)
            } else {
                None
            };
        }
        let mut chosen = None;
        for v in variants
            .iter()
            .filter(|v| attested.is_empty() || attested.contains(v))
        {
            if let Some(choice) = self.with_suffix(v, capital, true) {
                if chosen.as_ref().is_some_and(|other| *other != choice) {
                    return None;
                }
                chosen = Some(choice);
            }
        }
        chosen
    }

    fn normalize_word(&self, written: &str, name: bool, old: bool) -> String {
        let (k, own) = if written.is_ascii() {
            let own = written.to_ascii_lowercase();
            (own.replace('\'', ""), own)
        } else {
            let folded: String = written
                .nfd()
                .filter(|c| {
                    !matches!(
                        *c,
                        '\u{302}' | '\u{306}' | '\u{304}' | '\u{30a}' | '\u{308}'
                    )
                })
                .map(|c| match c {
                    'ə' => 'e',
                    'Ə' => 'E',
                    c => c,
                })
                .nfc()
                .collect();
            (key(&folded), folded.to_lowercase())
        };
        let Some((mut spelled, new)) =
            self.spell(&k, old, name, written.starts_with(char::is_uppercase))
        else {
            return recase(own, written);
        };
        if new == k
            && own.contains(['é', 'è'])
            && pujl(&own)
            && let Some(s) = self.forms(&k)
        {
            let attested = s
                .variants
                .clone()
                .any(|v| v.text == own && (v.reference || v.count >= 3));
            let adds = own.chars().count() == spelled.chars().count()
                && own
                    .chars()
                    .zip(spelled.chars())
                    .all(|(a, b)| a == b || (b == 'e' && matches!(a, 'é' | 'è')));
            if attested || (adds && !s.protect_accent) {
                spelled = own.clone();
            }
        }
        if spelled.contains('-') || (spelled.contains('\'') && !written.contains('\'')) {
            spelled = if new == k { own } else { new };
        }
        recase(spelled, written)
    }

    /// Normalize a document to PUJL using the default spelling policy.
    pub fn normalize(&self, input: &str) -> String {
        let text: String = input.chars().filter(|&c| c != '\u{ad}').nfc().collect();
        let old = words(&text).any(|(_, w)| {
            if !historical(&w.to_lowercase()) {
                return false;
            }
            let k = key(w);
            self.forms(&k).is_none() && modern(&k).iter().any(|v| self.forms(v).is_some())
        });
        let mut output = String::with_capacity(text.len());
        let mut at = 0;
        for (start, word) in words(&text) {
            output.push_str(&text[at..start]);
            let initial = text[..start]
                .trim_end()
                .chars()
                .next_back()
                .is_none_or(|c| ".!?:\"“‘(".contains(c));
            output.push_str(&self.normalize_word(
                word,
                !initial && word.starts_with(char::is_uppercase),
                old,
            ));
            at = start + word.len();
        }
        output.push_str(&text[at..]);
        output
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn historical_order_and_limit() {
        assert_eq!(
            modern("djoewitji"),
            ["juwici", "juwityi", "dyuwici", "dyuwityi"]
        );
        let choices = modern("djtjdjtjdj");
        assert_eq!(choices.len(), 16);
        assert_eq!(choices[0], "jcjcj");
        assert_eq!(choices[15], "jtydytydy");
    }

    #[test]
    fn vowel_alternatives() {
        assert_eq!(final_a("konco"), ["konca", "kanca"]);
        assert_eq!(final_a("sego"), ["sega"]);
        assert!(final_a("video").is_empty());
    }

    #[test]
    fn word_boundaries_and_keys() {
        let text = "ꦲ 2a’b'e\u{301}-c";
        assert_eq!(
            words(text).collect::<Vec<_>>(),
            [(0, "ꦲ"), (5, "a’b'e\u{301}"), (15, "c")]
        );
        assert_eq!(key("A’b'é"), "abe");
    }
}
