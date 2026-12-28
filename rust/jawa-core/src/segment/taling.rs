//! Restore only the distinction between é and è, as in taling.py.
use crate::{
    Dictionary,
    normalize::{key, pujl},
};
use unicode_normalization::UnicodeNormalization;

fn standard<'a>(dict: &'a Dictionary, k: &'a str) -> Option<&'a str> {
    let s = dict.forms(k)?;
    s.known().then(|| s.best()).flatten().filter(|w| pujl(w))
}

fn spelling(dict: &Dictionary, word: &str) -> Option<String> {
    let k = key(word);
    if let Some(s) = standard(dict, &k) {
        return Some(s.to_owned());
    }
    const PREFIXES: &[&str] = &[
        "", "dipun", "kapi", "kami", "pra", "dak", "tak", "kok", "di", "ka", "ke", "sa", "pa",
        "pi", "ma", "a",
    ];
    const NASAL: &[(&str, &str)] = &[
        ("ny", "s"),
        ("ny", "c"),
        ("ny", ""),
        ("ng", "k"),
        ("ng", ""),
        ("m", "p"),
        ("m", "w"),
        ("m", ""),
        ("n", "t"),
        ("n", ""),
    ];
    const SUFFIXES: &[&str] = &[
        "", "nipun", "ipun", "kaken", "aken", "kaké", "aké", "ané", "ana", "né", "na", "ni", "an",
        "ku", "mu", "é", "a", "i", "en",
    ];
    let mut best = None;
    let mut rank = (0, 0);
    for &suffix in SUFFIXES {
        let Some(body) = k.strip_suffix(&key(suffix)) else {
            continue;
        };
        for (prefix, replace) in PREFIXES
            .iter()
            .map(|&p| (p, ""))
            .chain(NASAL.iter().copied())
        {
            if prefix.is_empty() && suffix.is_empty() {
                continue;
            }
            let Some(rest) = body.strip_prefix(prefix) else {
                continue;
            };
            let root = format!("{replace}{rest}");
            let len = root.chars().count();
            if len < 3 || root == k {
                continue;
            }
            let Some(forms) = dict.forms(&root) else {
                continue;
            };
            if (len, forms.total) <= rank || !forms.variants.clone().any(|v| v.reference) {
                continue;
            }
            let Some(s) = forms.best().filter(|w| pujl(w)) else {
                continue;
            };
            let mut stem = s.to_owned();
            if matches!(suffix, "ni" | "kaké" | "kaken") && stem.ends_with('é') {
                stem.pop();
                if let Some(i) = stem.rfind(['a', 'i', 'u', 'e', 'o', 'é', 'è'])
                    && stem[i..].starts_with('é')
                {
                    stem.replace_range(i..i + 'é'.len_utf8(), "è");
                }
                stem.push('è');
            }
            let mut derived: String = word.to_lowercase().chars().take(prefix.len()).collect();
            derived.extend(stem.chars().skip(replace.len()));
            derived.push_str(suffix);
            if key(&derived) == k {
                rank = (len, forms.total);
                best = Some(derived);
            }
        }
    }
    best
}

fn vowel(c: char) -> bool {
    "aiueoéèAIUEOÉÈ".contains(c)
}

pub(super) fn respell(dict: &Dictionary, word: &str) -> String {
    let word: String = word.nfc().collect();
    if !word.contains(['é', 'è', 'É', 'È']) {
        return word;
    }
    let (prefix, rest, spelled) = if let Some(s) = spelling(dict, &word) {
        ("", &word[..], s)
    } else if word.starts_with(['h', 'H'])
        && word[1..].starts_with(vowel)
        && word.chars().nth(2).is_some()
        && let Some(s) = spelling(dict, &word[1..])
    {
        (&word[..1], &word[1..], s)
    } else {
        return word;
    };
    if rest.chars().count() != spelled.chars().count() || key(rest) != key(&spelled) {
        return word;
    }
    let mut out = prefix.to_owned();
    for (c, t) in rest.chars().zip(spelled.chars()) {
        out.push(if "éèÉÈ".contains(c) && "éè".contains(t) {
            if c.is_uppercase() {
                t.to_uppercase().next().unwrap()
            } else {
                t
            }
        } else {
            c
        });
    }
    out
}
