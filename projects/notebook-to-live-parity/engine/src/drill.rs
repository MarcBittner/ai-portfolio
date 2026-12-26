//! Stops the live engine in the middle of the run, starts it again, and compares with a run that never stopped.

use serde::Serialize;

use crate::batch::{pnl, Decision};
use crate::data::Data;
use crate::live::{self, Engine, Event};
use crate::Settings;

/// Bars of all symbols together between two snapshots, per symbol.
pub const SNAPSHOT_BARS: usize = 32;
/// A replay starts a little early on purpose: the log may hand out events twice.
pub const OVERLAP: usize = 8;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Restart {
    /// Empty memory, and it believes it holds nothing.
    Empty,
    /// Last snapshot, replay of what it missed, and it asks the venue what it holds.
    Snapshot { damaged: bool },
}

#[derive(Debug, Serialize)]
pub struct Drill {
    pub crash: i64,
    pub back: i64,
    /// Bars nobody traded because the process was down.
    pub missed: usize,
    /// Bars after the restart, and how many got another decision than without the stop.
    pub after: usize,
    pub wrong: usize,
    /// From here on every decision is right again; none if that does not happen.
    pub right_from: Option<i64>,
    /// Symbol and position held at the venue that the engine does not know of, in units.
    pub unknown: Vec<(usize, i8)>,
    pub cost: f64,
    pub replayed: usize,
    pub ignored: usize,
    pub snapshot_bytes: usize,
    pub snapshot_at: Option<i64>,
    pub refused: Option<String>,
}

pub struct Plan<'a> {
    data: &'a Data,
    settings: &'a Settings,
    split_words: bool,
    events: Vec<(i64, Event)>,
    calm: Vec<Decision>,
    calm_pnl: f64,
}

impl<'a> Plan<'a> {
    pub fn new(data: &'a Data, split_words: bool, settings: &'a Settings) -> Self {
        let calm = live::run(data, split_words, settings);
        let positions: Vec<i8> = calm.iter().map(|d| d.position).collect();
        let calm_pnl = pnl(data, &positions, false, settings).iter().sum();
        Plan { data, settings, split_words, events: live::events(data, settings.delay), calm, calm_pnl }
    }

    /// Stops right after the bars of `crash` and comes back `down` minutes later.
    pub fn run(&self, crash: i64, down: i64, how: Restart) -> Drill {
        let (data, s) = (self.data, self.settings);
        let back = crash + down;
        let stop = self.events.partition_point(|e| e.0 <= crash);
        let resume = self.events.partition_point(|e| e.0 <= back);
        let feed = |engine: &mut Engine, i: usize| {
            let (t, event) = self.events[i];
            engine.handle(data, t, event, self.split_words, s)
        };

        let mut engine = Engine::new(data.symbols.len());
        let mut snapshots: Vec<(i64, String)> = Vec::new();
        let mut bars = 0;
        // Only the last two snapshots before the stop can be asked for, so only they are written.
        let every = SNAPSHOT_BARS * data.symbols.len();
        let last = self.events[..stop].iter().filter(|e| matches!(e.1, Event::Bar(_))).count() / every;
        // What the venue holds after each bar.
        let mut book = vec![0i8; data.bars.len()];
        let mut held = vec![0i8; data.symbols.len()];
        for i in 0..stop {
            feed(&mut engine, i);
            engine.offset = i + 1;
            if let Event::Bar(b) = self.events[i].1 {
                held[data.bars[b].symbol] = engine.position(data.bars[b].symbol);
                book[b] = held[data.bars[b].symbol];
                bars += 1;
                if bars % every == 0 && bars / every + 1 >= last {
                    snapshots.push((self.events[i].0, engine.save()));
                }
            }
        }
        drop(engine);

        let (mut replayed, mut refused, mut used) = (0, None, None);
        let mut engine = Engine::new(data.symbols.len());
        if let Restart::Snapshot { damaged } = how {
            if damaged {
                if let Some((_, last)) = snapshots.last_mut() {
                    // One digit in the middle changes, as a half-written disk block would do it.
                    let at = last.len() / 2 + last[last.len() / 2..].find(|c: char| c.is_ascii_digit()).unwrap_or(0);
                    let digit = if &last[at..=at] == "7" { "3" } else { "7" };
                    last.replace_range(at..=at, digit);
                }
            }
            for (at, saved) in snapshots.iter().rev() {
                match Engine::restore(saved) {
                    Ok(e) => {
                        used = Some((*at, saved.len()));
                        engine = e;
                        break;
                    }
                    Err(why) => refused = Some(why),
                }
            }
            let from = engine.offset.saturating_sub(OVERLAP);
            for i in from..resume {
                feed(&mut engine, i);
            }
            replayed = resume - from;
        }
        let ignored = engine.ignored;

        let (mut missed, mut after, mut wrong, mut right_from) = (0, 0, 0, None);
        for (t, event) in &self.events[stop..resume] {
            if let Event::Bar(b) = event {
                debug_assert!(*t > crash);
                book[*b] = held[data.bars[*b].symbol];
                missed += 1;
            }
        }
        let mut believes: Vec<i8> = match how {
            Restart::Empty => vec![0; held.len()],
            Restart::Snapshot { .. } => held.clone(),
        };
        for i in resume..self.events.len() {
            let Some(d) = feed(&mut engine, i) else { continue };
            let Event::Bar(b) = self.events[i].1 else { continue };
            let symbol = data.bars[b].symbol;
            held[symbol] += d.position - believes[symbol];
            believes[symbol] = d.position;
            book[b] = held[symbol];
            after += 1;
            if d.position == self.calm[b].position {
                right_from.get_or_insert(self.events[i].0);
            } else {
                wrong += 1;
                right_from = None;
            }
        }
        let unknown = (0..held.len()).map(|i| (i, held[i] - believes[i])).filter(|u| u.1 != 0).collect();
        let cost = pnl(data, &book, false, s).iter().sum::<f64>() - self.calm_pnl;
        Drill {
            crash,
            back,
            missed,
            after,
            wrong,
            right_from,
            unknown,
            cost,
            replayed,
            ignored,
            snapshot_bytes: used.map_or(0, |u| u.1),
            snapshot_at: used.map(|u| u.0),
            refused,
        }
    }
}
