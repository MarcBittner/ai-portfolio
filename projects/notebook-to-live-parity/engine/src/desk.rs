//! What the page shows: the gap, its causes, single cases, and whether the port may be released.

use serde::Serialize;

use crate::batch::{self, Decision, Mistakes, CAUSES, SAME_BAR, SPLIT_WORDS};
use crate::data::Data;
use crate::drill::{Plan, Restart};
use crate::{live, tokens, Settings, MIN_BARS};

pub const DRILLS: usize = 24;
pub const DRILL_DOWN: i64 = 15;
pub const DELAYS: i64 = 30;

#[derive(Debug, Serialize)]
pub struct Cause {
    pub open: bool,
    /// Dollars of the gap.
    pub share: f64,
    /// Bars where both sides decide the same once only this one is corrected.
    pub settles: usize,
    pub cases: Vec<usize>,
}

#[derive(Debug, Serialize)]
pub struct Checks {
    pub same_decisions: bool,
    pub same_money: bool,
    pub restarts: bool,
    pub pays: bool,
    pub margin: bool,
}

#[derive(Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Verdict {
    Differs,
    LosesStateOnRestart,
    DoesNotPay,
    TooFragile,
    ShadowRun,
}

impl Checks {
    pub fn verdict(&self) -> Verdict {
        match self {
            c if !c.same_decisions || !c.same_money => Verdict::Differs,
            c if !c.restarts => Verdict::LosesStateOnRestart,
            c if !c.pays => Verdict::DoesNotPay,
            c if !c.margin => Verdict::TooFragile,
            _ => Verdict::ShadowRun,
        }
    }
}

#[derive(Debug, Serialize)]
pub struct Report {
    pub symbols: Vec<String>,
    pub headlines: usize,
    pub from: i64,
    pub to: i64,
    pub bars: usize,
    pub notebook: f64,
    pub port: f64,
    pub honest: f64,
    pub day_mean: f64,
    pub day_error: f64,
    pub days: usize,
    pub differ: usize,
    pub causes: Vec<Cause>,
    pub curve: Vec<(i64, f64, f64)>,
    pub restarts_ok: usize,
    pub restarts: usize,
    pub delays: Vec<(i64, f64)>,
    /// Largest extra delay up to which the corrected signal still pays, if it pays at all.
    pub delay_limit: Option<i64>,
    pub lag_median: i64,
    pub lag_p95: i64,
    pub times: Vec<i64>,
    pub checks: Checks,
    pub verdict: Verdict,
}

fn positions(d: &[Decision]) -> Vec<i8> {
    d.iter().map(|d| d.position).collect()
}

/// `fixed` says which mistakes are corrected; four sit in the notebook, the last in the port.
pub fn sides(fixed: &Mistakes) -> (Mistakes, Mistakes) {
    let (mut notebook, mut port) = ([false; CAUSES], [false; CAUSES]);
    for c in 0..CAUSES {
        if c == SPLIT_WORDS { port[c] = !fixed[c] } else { notebook[c] = !fixed[c] }
    }
    (notebook, port)
}

pub fn report(data: &Data, fixed: &Mistakes, snapshots: bool, s: &Settings) -> Report {
    let (nb, pt) = sides(fixed);
    let a = positions(&batch::decide(data, &nb, s));
    let b = positions(&live::run(data, pt[SPLIT_WORDS], s));
    let a_pnl = batch::pnl(data, &a, nb[SAME_BAR], s);
    let b_pnl = batch::pnl(data, &b, false, s);
    let share = batch::shares(data, &nb, &pt, s);
    let causes = (0..CAUSES)
        .map(|c| {
            let open = nb[c] || pt[c];
            let mut cases: Vec<usize> = if !open {
                Vec::new()
            } else if c == SAME_BAR {
                (0..a.len()).filter(|&i| a[i] == b[i] && a[i] != 0).collect()
            } else {
                let (mut m, mut n) = (nb, pt);
                m[c] = false;
                n[c] = false;
                let x = positions(&batch::decide(data, &m, s));
                let y = positions(&batch::decide(data, &n, s));
                (0..a.len()).filter(|&i| a[i] != b[i] && x[i] == y[i]).collect()
            };
            let settles = if c == SAME_BAR { 0 } else { cases.len() };
            let size = |i: usize| (a_pnl[i] - b_pnl[i]).abs();
            cases.sort_by(|&i, &j| size(j).total_cmp(&size(i)));
            cases.truncate(20);
            Cause { open, share: share[c], settles, cases }
        })
        .collect();

    let mut curve: Vec<(i64, f64, f64)> = Vec::new();
    let (mut sum_a, mut sum_b) = (0.0, 0.0);
    for (i, bar) in data.bars.iter().enumerate() {
        sum_a += a_pnl[i];
        sum_b += b_pnl[i];
        match curve.last_mut() {
            Some(p) if p.0 == bar.time => *p = (bar.time, sum_a, sum_b),
            _ => curve.push((bar.time, sum_a, sum_b)),
        }
    }
    let times: Vec<i64> = curve.iter().map(|p| p.0).collect();
    let step = curve.len().div_ceil(240);
    let last = *curve.last().unwrap();
    curve = curve.into_iter().step_by(step).collect();
    if curve.last() != Some(&last) {
        curve.push(last);
    }

    let clean = [false; CAUSES];
    let total = |s: &Settings| -> (Vec<f64>, f64) {
        let p = batch::pnl(data, &positions(&batch::decide(data, &clean, s)), false, s);
        let sum = p.iter().sum();
        (p, sum)
    };
    let (honest_bars, honest) = total(s);
    let (day_mean, day_error, days) = per_day(data, &honest_bars);
    let delays: Vec<(i64, f64)> =
        (0..=DELAYS).map(|d| (d, total(&Settings { delay: s.delay + d, ..*s }).1)).collect();
    let delay_limit = delays.iter().take_while(|d| d.1 > 0.0).last().map(|d| d.0);

    let how = if snapshots { Restart::Snapshot { damaged: false } } else { Restart::Empty };
    let plan = Plan::new(data, pt[SPLIT_WORDS], s);
    let restarts_ok = (1..=DRILLS)
        .map(|i| plan.run(times[(times.len() - 1) * i / (DRILLS + 1)], DRILL_DOWN, how))
        .filter(|d| d.wrong == 0 && d.unknown.is_empty())
        .count();

    let mut lags: Vec<i64> = data.headlines.iter().map(|h| h.received - h.published + s.delay).collect();
    lags.sort_unstable();
    let rank = |q: usize| lags[(lags.len() * q).div_ceil(100) - 1];

    let differ = (0..a.len()).filter(|&i| a[i] != b[i]).count();
    let checks = Checks {
        same_decisions: differ == 0,
        same_money: (sum_a - sum_b).abs() < 0.01,
        restarts: restarts_ok == DRILLS,
        pays: honest > 0.0,
        margin: delay_limit.is_some_and(|d| d >= s.margin),
    };
    let verdict = checks.verdict();
    Report {
        symbols: data.symbols.clone(),
        headlines: data.headlines.len(),
        from: times[0],
        to: last.0,
        bars: data.bars.len(),
        notebook: sum_a,
        port: sum_b,
        honest,
        day_mean,
        day_error,
        days,
        differ,
        causes,
        curve,
        restarts_ok,
        restarts: DRILLS,
        delays,
        delay_limit,
        lag_median: rank(50),
        lag_p95: rank(95),
        times,
        checks,
        verdict,
    }
}

/// Mean and standard error of the daily result, over days on which the signal could decide.
fn per_day(data: &Data, pnl: &[f64]) -> (f64, f64, usize) {
    let ready = data.by_symbol.iter().map(|b| data.bars[b[MIN_BARS - 1]].time).min().unwrap();
    let mut days = std::collections::BTreeMap::new();
    for (i, b) in data.bars.iter().enumerate() {
        if b.time >= ready {
            // A bar that closes at midnight belongs to the day before.
            *days.entry((b.time - 1).div_euclid(1440)).or_insert(0.0) += pnl[i];
        }
    }
    let (mean, std) = crate::stats(days.values().copied());
    (mean, std / (days.len() as f64).sqrt(), days.len())
}

#[derive(Debug, Serialize)]
pub struct Word {
    pub text: String,
    pub weight: f64,
}

#[derive(Debug, Serialize)]
pub struct Seen {
    pub story: String,
    pub revision: u32,
    pub text: String,
    pub published: i64,
    pub received: i64,
    pub score: f64,
    pub words: Vec<Word>,
}

#[derive(Debug, Serialize)]
pub struct Side {
    pub seen: Vec<Seen>,
    pub raw: f64,
    pub mean: f64,
    pub std: f64,
    pub z: f64,
    pub position: i8,
    pub pnl: f64,
}

#[derive(Debug, Serialize)]
pub struct Case {
    pub time: i64,
    pub symbol: String,
    pub before: Option<f64>,
    pub close: f64,
    pub next: Option<f64>,
    pub notebook: Side,
    pub port: Side,
}

pub fn case(data: &Data, fixed: &Mistakes, bar: usize, s: &Settings) -> Option<Case> {
    let b = data.bars.get(bar)?;
    let (nb, pt) = sides(fixed);
    let side = |m: &Mistakes, d: Vec<Decision>, same_bar: bool| {
        let split = usize::from(m[SPLIT_WORDS]);
        let seen = batch::used(data, m, s.delay, b.symbol, b.time)
            .iter()
            .map(|u| {
                let h = &data.headlines[u.row];
                let words = if split == 1 { tokens::first_port(&h.text) } else { tokens::notebook(&h.text) };
                Seen {
                    story: data.stories[h.story].clone(),
                    revision: h.revision,
                    text: h.text.clone(),
                    published: h.published,
                    received: h.received + s.delay,
                    score: h.score[split],
                    words: words
                        .into_iter()
                        .filter_map(|w| data.weights.get(&w).map(|x| Word { weight: *x, text: w }))
                        .collect(),
                }
            })
            .collect();
        let pnl = batch::pnl(data, &positions(&d), same_bar, s)[bar];
        let d = d[bar].clone();
        Side { seen, raw: d.raw, mean: d.mean, std: d.std, z: d.z, position: d.position, pnl }
    };
    let of = &data.by_symbol[b.symbol];
    let i = of.binary_search(&bar).ok()?;
    Some(Case {
        time: b.time,
        symbol: data.symbols[b.symbol].clone(),
        before: i.checked_sub(1).map(|i| data.bars[of[i]].close),
        close: b.close,
        next: of.get(i + 1).map(|&i| data.bars[i].close),
        notebook: side(&nb, batch::decide(data, &nb, s), nb[SAME_BAR]),
        port: side(&pt, live::run(data, pt[SPLIT_WORDS], s), false),
    })
}

/// The corrected decisions as a file the port's own tests can compare with.
pub fn expected(data: &Data, s: &Settings) -> String {
    let mut out = String::from("time,symbol,raw,z,position\n");
    // An empty sum is minus zero; adding zero writes it as 0.
    for (b, d) in data.bars.iter().zip(live::run(data, false, s)) {
        let symbol = &data.symbols[b.symbol];
        let quoted = if symbol.contains([',', '"', '\n']) { format!("\"{}\"", symbol.replace('"', "\"\"")) } else { symbol.clone() };
        out += &format!("{},{quoted},{:.6},{:.6},{}\n", crate::data::format_time(b.time), d.raw + 0.0, d.z + 0.0, d.position);
    }
    out
}
