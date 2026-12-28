//! Word boundaries with a margin over the best reading without each cut.
//! Keep ties stable by visiting candidates in start, then end, order.
use super::Candidate;

const MARGIN: f64 = 9.0;
const SPLIT_COST: f64 = 1.0;

pub(super) fn groups<'a>(
    words: &'a [Candidate<'a>],
    loose: &[bool],
) -> Vec<Vec<&'a Candidate<'a>>> {
    let n = loose.len() - 1;
    let mut forward = vec![f64::INFINITY; n + 1];
    let mut back = vec![None; n + 1];
    forward[0] = 0.0;
    for w in words {
        let cost = forward[w.start] + split(w.start != 0) + w.cost;
        if cost < forward[w.end] {
            forward[w.end] = cost;
            back[w.end] = Some(w);
        }
    }
    if !forward[n].is_finite() {
        return Vec::new();
    }
    let mut path = Vec::new();
    let mut at = n;
    while let Some(w) = back[at] {
        path.push(w);
        at = w.start;
    }
    path.reverse();
    if path.len() <= 1 {
        return vec![path];
    }

    let mut backward = vec![f64::INFINITY; n + 1];
    backward[n] = 0.0;
    for w in words.iter().rev() {
        let cost = w.cost + split(w.end < n) + backward[w.end];
        backward[w.start] = backward[w.start].min(cost);
    }
    let mut crossing = vec![f64::INFINITY; n + 1];
    for w in words {
        let cost =
            forward[w.start] + split(w.start != 0) + w.cost + split(w.end < n) + backward[w.end];
        // Intervocalic ha may belong to either neighbour. A competitor
        // must cross both of its boundaries to rule out a space.
        let first = w.start + 1 + usize::from(loose[w.start]);
        let end = w.end - usize::from(loose[w.end - 1]);
        if first < end {
            for value in &mut crossing[first..end] {
                *value = value.min(cost);
            }
        }
    }
    let mut result: Vec<Vec<_>> = Vec::new();
    for w in path {
        if w.start == 0 || crossing[w.start] - forward[n] >= MARGIN {
            result.push(Vec::new());
        }
        result.last_mut().unwrap().push(w);
    }
    result
}

fn split(boundary: bool) -> f64 {
    if boundary { SPLIT_COST } else { 0.0 }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn word(start: usize, end: usize, cost: f64) -> Candidate<'static> {
        Candidate {
            start,
            end,
            cost,
            reading: "x".into(),
            known: true,
        }
    }

    #[test]
    fn margin_ties_and_missing_paths() {
        let mut words = [word(0, 1, 2.), word(0, 2, 14.), word(1, 2, 2.)];
        assert_eq!(groups(&words, &[false; 3]).len(), 2);
        words[1].cost = 13.99;
        assert_eq!(groups(&words, &[false; 3])[0].len(), 2);
        words[1].cost = 5.;
        assert_eq!(groups(&words, &[false; 3])[0].len(), 1);
        assert!(groups(&words, &[false; 4]).is_empty());
    }

    #[test]
    fn competing_placements_of_ha() {
        let words = [
            word(0, 1, 2.),
            word(0, 2, 3.),
            word(1, 3, 2.),
            word(2, 3, 2.),
        ];
        assert_eq!(groups(&words, &[false; 4]).len(), 1);
        assert_eq!(groups(&words, &[false, true, false, false]).len(), 2);
    }
}
