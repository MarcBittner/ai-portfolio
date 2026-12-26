//! The production way: one event at a time, only the past in memory, and a state that can be saved.

use std::collections::{BTreeMap, VecDeque};

use serde::{Deserialize, Serialize};

use crate::batch::Decision;
use crate::data::Data;
use crate::{stats, target, Settings, MIN_BARS, SCALE_BARS, WINDOW};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    Headline(usize),
    Bar(usize),
}

/// The order in which production sees things. A headline that lands on the minute a bar closes is
/// already there when the bar is handled.
pub fn events(data: &Data, delay: i64) -> Vec<(i64, Event)> {
    let mut out: Vec<(i64, u8, Event)> = Vec::new();
    out.extend((0..data.headlines.len()).map(|i| (data.headlines[i].received + delay, 0, Event::Headline(i))));
    out.extend((0..data.bars.len()).map(|i| (data.bars[i].time, 1, Event::Bar(i))));
    out.sort_by_key(|e| (e.0, e.1));
    out.into_iter().map(|(t, _, e)| (t, e)).collect()
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
struct Story {
    since: i64,
    revision: u32,
    score: f64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
struct Book {
    stories: BTreeMap<usize, Story>,
    /// Stories still inside the window, oldest first.
    window: VecDeque<usize>,
    history: VecDeque<f64>,
    last_bar: Option<i64>,
    position: i8,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Engine {
    books: Vec<Book>,
    /// Events handled so far: where a replay has to go on.
    pub offset: usize,
    /// Events it already knew, or had a newer version of.
    pub ignored: usize,
}

impl Engine {
    pub fn new(symbols: usize) -> Self {
        Engine { books: vec![Book::default(); symbols], offset: 0, ignored: 0 }
    }

    pub fn position(&self, symbol: usize) -> i8 {
        self.books[symbol].position
    }

    pub fn handle(&mut self, data: &Data, at: i64, event: Event, split_words: bool, s: &Settings) -> Option<Decision> {
        match event {
            Event::Headline(i) => {
                let h = &data.headlines[i];
                let book = &mut self.books[h.symbol];
                let score = h.score[usize::from(split_words)];
                match book.stories.get_mut(&h.story) {
                    // Deliveries repeat and arrive out of order; the highest revision stays.
                    Some(known) if known.revision >= h.revision => self.ignored += 1,
                    Some(known) => {
                        known.revision = h.revision;
                        known.score = score;
                    }
                    // Stories stay known after they leave the window, so a late edit cannot bring one back.
                    None => {
                        book.stories.insert(h.story, Story { since: at, revision: h.revision, score });
                        book.window.push_back(h.story);
                    }
                }
                None
            }
            Event::Bar(b) => {
                let bar = &data.bars[b];
                let book = &mut self.books[bar.symbol];
                if book.last_bar.is_some_and(|t| t >= bar.time) {
                    self.ignored += 1;
                    return None;
                }
                book.last_bar = Some(bar.time);
                while book.window.front().is_some_and(|id| book.stories[id].since <= bar.time - WINDOW) {
                    book.window.pop_front();
                }
                // Summed in order of story, as the history does it, so both round the same way.
                let mut open: Vec<usize> = book.window.iter().copied().collect();
                open.sort_unstable();
                let raw = open.iter().map(|id| book.stories[id].score).sum();
                book.history.push_back(raw);
                if book.history.len() > SCALE_BARS {
                    book.history.pop_front();
                }
                let (mean, std) = if book.history.len() >= MIN_BARS {
                    stats(book.history.iter().copied())
                } else {
                    (0.0, 0.0)
                };
                let (z, position) = target(raw, mean, std, s.threshold);
                book.position = position;
                Some(Decision { raw, mean, std, z, position })
            }
        }
    }

    /// The state as text, led by its checksum.
    pub fn save(&self) -> String {
        let body = serde_json::to_string(self).expect("plain numbers and lists");
        format!("{:08x}{body}", crc32(body.as_bytes()))
    }

    pub fn restore(saved: &str) -> Result<Self, String> {
        let (sum, body) = saved.split_at_checked(8).ok_or("the snapshot is cut short")?;
        if u32::from_str_radix(sum, 16) != Ok(crc32(body.as_bytes())) {
            return Err("the checksum does not match".into());
        }
        serde_json::from_str(body).map_err(|e| e.to_string())
    }
}

pub fn run(data: &Data, split_words: bool, s: &Settings) -> Vec<Decision> {
    let mut engine = Engine::new(data.symbols.len());
    let mut out = Vec::with_capacity(data.bars.len());
    for (t, event) in events(data, s.delay) {
        out.extend(engine.handle(data, t, event, split_words, s));
    }
    out
}

fn crc32(bytes: &[u8]) -> u32 {
    !bytes.iter().fold(!0u32, |crc, b| {
        (0..8).fold(crc ^ u32::from(*b), |c, _| (c >> 1) ^ (0xEDB8_8320 & (c & 1).wrapping_neg()))
    })
}
