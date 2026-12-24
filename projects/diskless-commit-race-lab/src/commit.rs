//! The commit rules. The race finder and the running engines both drive this code.
//!
//! Data goes to object storage first. A numbered commit object then says which offsets it holds.
//! No engine owns a partition, so what keeps the log in order is how an engine takes the next number.

use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet, VecDeque};
use std::hash::Hash;

pub type ObjectId = u64;

/// The same number of batches a Kafka broker remembers per producer, and the most a client may have in flight.
pub const REMEMBERED: usize = 5;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    /// Create a commit only if its number is still free.
    pub free_number: bool,
    /// Check the producer's sequence against the shared log, not against this engine's memory.
    pub check_sequence: bool,
    /// Check again after a number was taken or an answer got lost.
    pub check_again: bool,
    /// The cleaner writes into the log that an upload is barred before it deletes it.
    pub bar_first: bool,
}

impl Rules {
    pub const ALL: Rules = Rules {
        free_number: true,
        check_sequence: true,
        check_again: true,
        bar_first: true,
    };
    pub const NONE: Rules = Rules {
        free_number: false,
        check_sequence: false,
        check_again: false,
        bar_first: false,
    };
}

/// One record batch. `at` and `len` say where its bytes are inside the uploaded object.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Batch {
    pub partition: i32,
    pub producer: i64,
    pub epoch: i16,
    pub seq: i32,
    pub count: i32,
    pub at: usize,
    pub len: usize,
}

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Placed {
    pub batch: Batch,
    pub base: i64,
}

#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Entry {
    Add { object: ObjectId, engine: u8, placed: Vec<Placed> },
    Bar { object: ObjectId },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize)]
pub enum Answer {
    At(i64),
    /// Already written, but so long ago that its offset is no longer remembered.
    Repeated,
    Gap,
    Fenced,
}

#[derive(Clone, Debug)]
struct Producer {
    epoch: i16,
    next: i32,
    recent: VecDeque<(i32, i32, i64)>,
}

#[derive(Clone, Debug)]
pub struct Stored {
    pub base: i64,
    pub count: i32,
    pub object: ObjectId,
    pub at: usize,
    pub len: usize,
}

#[derive(Clone, Debug, Default)]
pub struct Part {
    pub next: i64,
    pub batches: Vec<Stored>,
    producers: HashMap<i64, Producer>,
}

/// What the commit log says up to `tip`.
#[derive(Clone, Debug, Default)]
pub struct View {
    pub tip: u64,
    /// Set when sequences are checked against one engine's memory only.
    only: Option<u8>,
    pub parts: HashMap<i32, Part>,
    pub barred: HashSet<ObjectId>,
    pub used: HashSet<ObjectId>,
}

/// Sequences run from 0 to `i32::MAX` and start again at 0.
pub fn seq_add(seq: i32, count: i32) -> i32 {
    ((i64::from(seq) + i64::from(count)) % (1 << 31)) as i32
}

fn check(known: Option<&Producer>, b: &Batch, strict: bool) -> Option<Answer> {
    if b.producer < 0 {
        return None;
    }
    let Some(p) = known else {
        return (strict && b.seq != 0).then_some(Answer::Gap);
    };
    if b.epoch < p.epoch {
        return Some(Answer::Fenced);
    }
    if b.epoch > p.epoch {
        return (b.seq != 0).then_some(Answer::Gap);
    }
    if let Some(&(_, _, base)) = p.recent.iter().find(|r| r.0 == b.seq && r.1 == b.count) {
        return Some(Answer::At(base));
    }
    if b.seq == p.next {
        return None;
    }
    let behind = (i64::from(p.next) - i64::from(b.seq)).rem_euclid(1 << 31);
    if behind < 1 << 30 {
        Some(Answer::Repeated)
    } else {
        strict.then_some(Answer::Gap)
    }
}

fn learn(known: Option<Producer>, b: &Batch, base: i64) -> Producer {
    let mut p = known.filter(|p| p.epoch == b.epoch).unwrap_or(Producer {
        epoch: b.epoch,
        next: 0,
        recent: VecDeque::new(),
    });
    p.next = seq_add(b.seq, b.count);
    p.recent.push_back((b.seq, b.count, base));
    if p.recent.len() > REMEMBERED {
        p.recent.pop_front();
    }
    p
}

impl View {
    pub fn new(engine: u8, rules: Rules) -> View {
        View {
            only: (!rules.check_sequence).then_some(engine),
            ..View::default()
        }
    }

    pub fn apply(&mut self, e: &Entry) {
        self.tip += 1;
        match e {
            Entry::Bar { object } => {
                self.barred.insert(*object);
            }
            Entry::Add { object, engine, placed } => {
                self.used.insert(*object);
                for Placed { batch: b, base } in placed {
                    let part = self.parts.entry(b.partition).or_default();
                    part.next = base + i64::from(b.count);
                    part.batches.push(Stored {
                        base: *base,
                        count: b.count,
                        object: *object,
                        at: b.at,
                        len: b.len,
                    });
                    if b.producer >= 0 && self.only.is_none_or(|own| own == *engine) {
                        let p = learn(part.producers.remove(&b.producer), b, *base);
                        part.producers.insert(b.producer, p);
                    }
                }
            }
        }
    }

    pub fn next_offset(&self, partition: i32) -> i64 {
        self.parts.get(&partition).map_or(0, |p| p.next)
    }

    /// The batch that holds this offset.
    pub fn find(&self, partition: i32, offset: i64) -> Option<&Stored> {
        let all = &self.parts.get(&partition)?.batches;
        let i = all.partition_point(|b| b.base + i64::from(b.count) <= offset);
        all.get(i).filter(|b| b.base <= offset)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Step {
    Upload,
    Read,
    Put,
    Reply,
}

/// One upload on its way into the log. The caller does the input and output that `step` asks for and reports back.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub struct Append {
    pub engine: u8,
    pub object: ObjectId,
    pub batches: Vec<Batch>,
    pub step: Step,
    pub number: u64,
    pub placed: Vec<Placed>,
    pub answers: Vec<Option<Answer>>,
    checked: bool,
}

impl Append {
    pub fn new(engine: u8, object: ObjectId, batches: Vec<Batch>) -> Append {
        let answers = vec![None; batches.len()];
        Append {
            engine,
            object,
            batches,
            step: Step::Upload,
            number: 0,
            placed: vec![],
            answers,
            checked: false,
        }
    }

    pub fn uploaded(&mut self) {
        debug_assert_eq!(self.step, Step::Upload);
        self.step = Step::Read;
    }

    /// The engine has read the log to its tip. `fresh` names a new upload if the old one was barred.
    pub fn read(&mut self, view: &View, rules: Rules, fresh: impl FnOnce() -> ObjectId) {
        debug_assert_eq!(self.step, Step::Read);
        self.number = view.tip;
        if self.checked && !rules.check_again {
            let mut next = HashMap::new();
            for p in &mut self.placed {
                let at = next.entry(p.batch.partition).or_insert_with(|| view.next_offset(p.batch.partition));
                p.base = *at;
                *at += i64::from(p.batch.count);
            }
            self.step = Step::Put;
            return;
        }
        if view.used.contains(&self.object) {
            // The answer got lost, the commit did not.
            self.finish();
            return;
        }
        if view.barred.contains(&self.object) {
            self.object = fresh();
            self.step = Step::Upload;
            return;
        }
        let mut next: HashMap<i32, i64> = HashMap::new();
        let mut known: HashMap<(i32, i64), Producer> = HashMap::new();
        self.placed.clear();
        for (b, answer) in self.batches.iter().zip(&mut self.answers) {
            let key = (b.partition, b.producer);
            let seen = known.get(&key).or_else(|| view.parts.get(&b.partition)?.producers.get(&b.producer));
            *answer = check(seen, b, rules.check_sequence);
            if answer.is_none() {
                let at = next.entry(b.partition).or_insert_with(|| view.next_offset(b.partition));
                let p = learn(seen.cloned(), b, *at);
                known.insert(key, p);
                self.placed.push(Placed { batch: b.clone(), base: *at });
                *at += i64::from(b.count);
            }
        }
        self.checked = true;
        if self.placed.is_empty() {
            self.step = Step::Reply
        } else {
            self.step = Step::Put
        }
    }

    pub fn entry(&self) -> Entry {
        Entry::Add {
            object: self.object,
            engine: self.engine,
            placed: self.placed.clone(),
        }
    }

    /// `won` is false when the number was taken and also when no answer came back.
    pub fn put(&mut self, won: bool) {
        debug_assert_eq!(self.step, Step::Put);
        if won { self.finish() } else { self.step = Step::Read }
    }

    /// What decides the next steps: the number counts only for a put, the answers only for a reply.
    pub fn essence(&self, rules: Rules) -> impl Hash + '_ {
        let number = (self.step == Step::Put).then_some(self.number);
        let answers = (self.step == Step::Reply).then_some(&self.answers);
        let placed = (self.step == Step::Put || (self.checked && !rules.check_again)).then_some(&self.placed);
        (self.engine, self.step, self.checked, number, answers, placed)
    }

    fn finish(&mut self) {
        let mut placed = self.placed.iter();
        for a in self.answers.iter_mut().filter(|a| a.is_none()) {
            *a = placed.next().map(|p| Answer::At(p.base));
        }
        self.step = Step::Reply;
    }
}
