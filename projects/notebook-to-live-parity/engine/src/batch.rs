//! The notebook's way: the whole history at once. Each switch turns one known mistake on or off.

use crate::data::Data;
use crate::{stats, target, Settings, MIN_BARS, SCALE_BARS, WINDOW};

pub const PUBLISHED: usize = 0;
pub const FINAL_TEXT: usize = 1;
pub const WHOLE_SAMPLE: usize = 2;
pub const SAME_BAR: usize = 3;
pub const SPLIT_WORDS: usize = 4;
pub const CAUSES: usize = 5;

/// `true` means the mistake is still in.
pub type Mistakes = [bool; CAUSES];

#[derive(Clone, Debug, PartialEq)]
pub struct Decision {
    pub raw: f64,
    pub mean: f64,
    pub std: f64,
    pub z: f64,
    pub position: i8,
}

/// One story as a bar sees it: index of the headline row used, and the time it entered the window.
#[derive(Clone, Debug, PartialEq)]
pub struct Used {
    pub row: usize,
    pub since: i64,
}

/// Stories in the window of one bar, in order of story.
pub fn used(data: &Data, m: &Mistakes, delay: i64, symbol: usize, t: i64) -> Vec<Used> {
    pick(data, &stories_of(data, symbol, m, delay), m, delay, t)
}

/// When a headline row counts as known: at its publish time with the mistake, else on arrival.
fn clock(data: &Data, m: &Mistakes, delay: i64, row: usize) -> i64 {
    let h = &data.headlines[row];
    if m[PUBLISHED] { h.published } else { h.received + delay }
}

/// One story of a symbol: the minute it entered the window, and its rows with revisions rising.
struct Story {
    since: i64,
    rows: Vec<usize>,
}

/// Stories of one symbol in the order they became known.
fn stories_of(data: &Data, symbol: usize, m: &Mistakes, delay: i64) -> Vec<Story> {
    let mut rows: Vec<usize> =
        (0..data.headlines.len()).filter(|&i| data.headlines[i].symbol == symbol).collect();
    rows.sort_by_key(|&i| (data.headlines[i].story, data.headlines[i].revision));
    let mut out: Vec<Vec<usize>> = Vec::new();
    for i in rows {
        match out.last_mut() {
            Some(g) if data.headlines[g[0]].story == data.headlines[i].story => g.push(i),
            _ => out.push(vec![i]),
        }
    }
    let since = |rows: &[usize]| rows.iter().map(|&i| clock(data, m, delay, i)).min().unwrap();
    let mut out: Vec<Story> = out.into_iter().map(|rows| Story { since: since(&rows), rows }).collect();
    out.sort_by_key(|s| s.since);
    out
}

fn pick(data: &Data, stories: &[Story], m: &Mistakes, delay: i64, t: i64) -> Vec<Used> {
    let from = stories.partition_point(|s| s.since <= t - WINDOW);
    let to = stories.partition_point(|s| s.since <= t);
    let mut out: Vec<Used> = stories[from..to]
        .iter()
        .map(|s| {
            let row = if m[FINAL_TEXT] {
                *s.rows.last().unwrap()
            } else {
                *s.rows.iter().rev().find(|&&i| clock(data, m, delay, i) <= t).unwrap()
            };
            Used { row, since: s.since }
        })
        .collect();
    out.sort_by_key(|u| data.headlines[u.row].story);
    out
}

/// One decision for each bar, in the order of `data.bars`.
pub fn decide(data: &Data, m: &Mistakes, s: &Settings) -> Vec<Decision> {
    let blank = Decision { raw: 0.0, mean: 0.0, std: 0.0, z: 0.0, position: 0 };
    let mut out = vec![blank; data.bars.len()];
    for (symbol, bars) in data.by_symbol.iter().enumerate() {
        let stories = stories_of(data, symbol, m, s.delay);
        let raw: Vec<f64> = bars
            .iter()
            .map(|&b| {
                pick(data, &stories, m, s.delay, data.bars[b].time)
                    .iter()
                    .map(|u| data.headlines[u.row].score[usize::from(m[SPLIT_WORDS])])
                    .sum()
            })
            .collect();
        let whole = stats(raw.iter().copied());
        for (i, &b) in bars.iter().enumerate() {
            let (mean, std) = if m[WHOLE_SAMPLE] {
                whole
            } else if i + 1 >= MIN_BARS {
                stats(raw[(i + 1).saturating_sub(SCALE_BARS)..=i].iter().copied())
            } else {
                (0.0, 0.0)
            };
            let (z, position) = target(raw[i], mean, std, s.threshold);
            out[b] = Decision { raw: raw[i], mean, std, z, position };
        }
    }
    out
}

/// Dollars earned on each bar by the position decided there.
pub fn pnl(data: &Data, positions: &[i8], same_bar: bool, s: &Settings) -> Vec<f64> {
    let mut out = vec![0.0; data.bars.len()];
    for bars in &data.by_symbol {
        let mut held = 0.0;
        for (i, &b) in bars.iter().enumerate() {
            let position = f64::from(positions[b]);
            let from = if same_bar { i.checked_sub(1) } else { Some(i) };
            let to = if same_bar { Some(&b) } else { bars.get(i + 1) };
            let move_ = match (from, to) {
                (Some(f), Some(&t)) => data.bars[t].close / data.bars[bars[f]].close - 1.0,
                _ => 0.0,
            };
            out[b] = s.notional * (position * move_ - (position - held).abs() * s.cost_bps / 1e4);
            held = position;
        }
    }
    out
}

/// Shares the money between two versions over the mistakes that differ. Each share is the change
/// a mistake makes, averaged over every order of correcting them, so the shares sum to the gap.
pub fn shares(data: &Data, notebook: &Mistakes, port: &Mistakes, s: &Settings) -> [f64; CAUSES] {
    let open: Vec<usize> = (0..CAUSES).filter(|&c| notebook[c] != port[c]).collect();
    let n = open.len();
    let total: Vec<f64> = (0..1usize << n)
        .map(|set| {
            let mut m = *port;
            for (bit, &c) in open.iter().enumerate() {
                if set >> bit & 1 == 1 {
                    m[c] = notebook[c];
                }
            }
            let positions: Vec<i8> = decide(data, &m, s).iter().map(|d| d.position).collect();
            pnl(data, &positions, m[SAME_BAR], s).iter().sum()
        })
        .collect();
    let factorial = |k: usize| (1..=k).product::<usize>() as f64;
    let mut out = [0.0; CAUSES];
    for (bit, &c) in open.iter().enumerate() {
        for set in (0..1usize << n).filter(|set| set >> bit & 1 == 0) {
            let k = set.count_ones() as usize;
            let weight = factorial(k) * factorial(n - k - 1) / factorial(n);
            out[c] += weight * (total[set | 1 << bit] - total[set]);
        }
    }
    out
}
