//! Tries every order in which the steps of two engines, their producers and the cleaner can happen.

use crate::commit::{Answer, Append, Batch, Entry, ObjectId, Rules, Step, View};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::sync::Arc;

/// Above this the search stops and says that it is not complete.
pub const MOST_STATES: usize = 250_000;
const COUNT: i32 = 3;
/// A producer was told that its batch is a repeat, but not where it stands.
const SOMEWHERE: i64 = -1;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Setup {
    /// Batches of producer P and of producer Q.
    pub p: u8,
    pub q: u8,
    /// How often a producer may give up waiting and send a batch to the other engine.
    pub retries: u8,
    /// How often the answer to a commit may get lost.
    pub lost: u8,
    pub cleaner: bool,
}

impl Setup {
    pub const START: Setup = Setup {
        p: 1,
        q: 1,
        retries: 1,
        lost: 1,
        cleaner: true,
    };

    pub fn problem(&self) -> Option<&'static str> {
        if self.p == 0 || self.p > 3 || self.q > 2 {
            Some("Producer P sends 1 to 3 batches, producer Q sends 0 to 2.")
        } else if self.retries > 2 || self.lost > 2 {
            Some("At most 2 resends and 2 lost answers.")
        } else {
            None
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Event {
    Send { who: usize, i: usize },
    Resend { who: usize, i: usize },
    Work { job: usize },
    WorkLost { job: usize },
    Pick { object: ObjectId },
    Clean,
}

impl Event {
    pub fn code(self) -> String {
        match self {
            Event::Send { who, i } => format!("send-{who}-{i}"),
            Event::Resend { who, i } => format!("resend-{who}-{i}"),
            Event::Work { job } => format!("work-{job}"),
            Event::WorkLost { job } => format!("lost-{job}"),
            Event::Pick { object } => format!("pick-{object}"),
            Event::Clean => "clean".into(),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
struct Job {
    who: usize,
    i: usize,
    append: Append,
    done: bool,
}

#[derive(Clone, Debug, PartialEq, Eq, Hash, Default)]
struct Sent {
    times: u8,
    engine: u8,
    acked: Option<i64>,
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
enum Cleaner {
    Off,
    Ready,
    Bar { object: ObjectId, number: u64 },
    Delete { object: ObjectId },
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub struct World {
    rules: Rules,
    // Shared between states: one event changes one entry or one job, and a large search holds many states.
    log: Vec<Arc<Entry>>,
    jobs: Vec<Arc<Job>>,
    sent: [Vec<Sent>; 2],
    deleted: Vec<ObjectId>,
    retries: u8,
    lost: u8,
    cleaner: Cleaner,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    Lost,
    Twice,
    OutOfOrder,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Fault {
    pub kind: Kind,
    pub batch: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Row {
    pub code: String,
    /// 0 producers, 1 engine A, 2 engine B, 3 cleaner
    pub lane: u8,
    pub text: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Cell {
    pub number: usize,
    pub text: String,
    pub offsets: String,
    pub object: String,
    pub deleted: bool,
    pub acked: bool,
}

fn name(who: usize, i: usize) -> String {
    format!("{}{}", ["P", "Q"][who], i + 1)
}
/// Named after what it holds, not numbered, so that the order of two sends does not make two states out of one.
fn object(who: usize, i: usize, times: u8) -> ObjectId {
    (who * 100 + i * 10) as u64 + u64::from(times)
}
fn object_name(o: ObjectId) -> String {
    let times = o % 10;
    format!(
        "{}{}",
        name((o / 100) as usize, (o / 10 % 10) as usize),
        if times < 2 { String::new() } else { format!(" (copy {times})") }
    )
}
fn engine_name(e: u8) -> &'static str {
    ["A", "B"][usize::from(e)]
}
fn offsets(base: i64) -> String {
    format!("{base} to {}", base + i64::from(COUNT) - 1)
}

impl World {
    pub fn new(rules: Rules, s: Setup) -> World {
        World {
            rules,
            log: vec![],
            jobs: vec![],
            sent: [vec![Sent::default(); s.p.into()], vec![Sent::default(); s.q.into()]],
            deleted: vec![],
            retries: s.retries,
            lost: s.lost,
            cleaner: if s.cleaner { Cleaner::Ready } else { Cleaner::Off },
        }
    }

    fn view(&self, engine: u8) -> View {
        let mut v = View::new(engine, self.rules);
        self.log.iter().for_each(|e| v.apply(e));
        v
    }

    fn in_log(&self, object: ObjectId) -> bool {
        self.log.iter().any(|e| matches!(&**e, Entry::Add { object: o, .. } if *o == object))
    }

    pub fn events(&self) -> Vec<Event> {
        // An upload can only make more things possible, and an answer that changes nothing cannot matter.
        // Doing them at once hides no race and saves many states.
        let at_once = |j: &Arc<Job>| match j.append.step {
            Step::Upload => true,
            Step::Reply => !j.done && (self.sent[j.who][j.i].acked.is_some() || !matches!(j.append.answers[0], Some(Answer::At(_) | Answer::Repeated))),
            _ => false,
        };
        if let Some(job) = self.jobs.iter().position(at_once) {
            return vec![Event::Work { job }];
        }
        let mut out = vec![];
        for (who, all) in self.sent.iter().enumerate() {
            if let Some(i) = all.iter().position(|s| s.times == 0) {
                out.push(Event::Send { who, i });
            }
            if self.retries > 0 {
                out.extend(
                    (0..all.len())
                        .filter(|&i| all[i].times > 0 && all[i].acked.is_none())
                        .map(|i| Event::Resend { who, i }),
                );
            }
        }
        for (job, j) in self.jobs.iter().enumerate().filter(|(_, j)| !j.done) {
            out.push(Event::Work { job });
            if j.append.step == Step::Put && self.lost > 0 {
                out.push(Event::WorkLost { job });
            }
        }
        match self.cleaner {
            Cleaner::Off => {}
            Cleaner::Ready => out.extend(self.unused().map(|object| Event::Pick { object })),
            _ => out.push(Event::Clean),
        }
        out
    }

    /// Uploads that no commit names. The cleaner cannot tell a dead one from a slow one.
    fn unused(&self) -> impl Iterator<Item = ObjectId> + '_ {
        self.jobs
            .iter()
            .filter(|j| j.append.step != Step::Upload && !self.in_log(j.append.object) && !self.deleted.contains(&j.append.object))
            .map(|j| j.append.object)
    }

    fn put(&mut self, number: u64, e: Entry) -> bool {
        let n = number as usize;
        if n == self.log.len() {
            self.log.push(Arc::new(e));
        } else if self.rules.free_number {
            return false;
        } else {
            self.log[n] = Arc::new(e);
        }
        true
    }

    fn start(&mut self, who: usize, i: usize, engine: u8) {
        let batch = Batch {
            partition: 0,
            producer: who as i64,
            epoch: 0,
            seq: i as i32 * COUNT,
            count: COUNT,
            at: 0,
            len: 0,
        };
        let s = &mut self.sent[who][i];
        s.times += 1;
        s.engine = engine;
        let object = object(who, i, s.times);
        self.jobs.push(Arc::new(Job {
            who,
            i,
            append: Append::new(engine, object, vec![batch]),
            done: false,
        }));
    }

    /// Does one event and says what happened. `None` if the event is not possible now.
    pub fn go(&mut self, ev: Event) -> Option<Row> {
        if !self.events().contains(&ev) {
            return None;
        }
        let (lane, text) = match ev {
            Event::Send { who, i } => {
                let engine = who as u8;
                self.start(who, i, engine);
                (0, format!("Sends batch {} to engine {}", name(who, i), engine_name(engine)))
            }
            Event::Resend { who, i } => {
                self.retries -= 1;
                let engine = 1 - self.sent[who][i].engine;
                self.start(who, i, engine);
                (
                    0,
                    format!("Has no answer for {}. Sends it again, to engine {}", name(who, i), engine_name(engine)),
                )
            }
            Event::Work { job } | Event::WorkLost { job } => self.work(job, matches!(ev, Event::WorkLost { .. })),
            Event::Pick { object } => {
                let number = self.log.len() as u64;
                self.cleaner = if self.rules.bar_first {
                    Cleaner::Bar { object, number }
                } else {
                    Cleaner::Delete { object }
                };
                (3, format!("Finds upload {} in no commit and takes it for a leftover", object_name(object)))
            }
            Event::Clean => (3, self.clean()),
        };
        Some(Row { code: ev.code(), lane, text })
    }

    fn work(&mut self, job: usize, lose: bool) -> (u8, String) {
        let mut a = self.jobs[job].append.clone();
        let batch = name(self.jobs[job].who, self.jobs[job].i);
        let text = match a.step {
            Step::Upload => {
                a.uploaded();
                format!("Uploads {}", object_name(a.object))
            }
            Step::Read => {
                let view = self.view(a.engine);
                let old = a.object;
                let again = a.number;
                let first = a.placed.is_empty();
                let again_as = &mut self.sent[self.jobs[job].who][self.jobs[job].i];
                a.read(&view, self.rules, || {
                    again_as.times += 1;
                    object(self.jobs[job].who, self.jobs[job].i, again_as.times)
                });
                match (a.step, a.answers[0]) {
                    (Step::Upload, _) => format!("Reads the log: upload {} is barred. Will upload {batch} again", object_name(old)),
                    (Step::Put, _) if !first && !self.rules.check_again => {
                        format!("Sees that number {again} is used and moves {batch} to number {}, unchecked", a.number)
                    }
                    (Step::Put, _) => format!("Reads the log: {batch} is new, the next number is {}", a.number),
                    (_, Some(Answer::At(base))) => format!("Reads the log: {batch} is already at offsets {}", offsets(base)),
                    (_, Some(Answer::Repeated)) => format!("Reads the log: takes {batch} for an old repeat, because a later batch is there"),
                    (_, Some(Answer::Gap)) => format!("Reads the log: a batch before {batch} is missing"),
                    _ => format!("Reads the log: {batch} cannot be added"),
                }
            }
            Step::Put => {
                let n = a.number;
                let over = (n as usize) < self.log.len();
                let won = self.put(n, a.entry());
                if lose {
                    self.lost -= 1;
                }
                let base = a.placed[0].base;
                a.put(won && !lose);
                match (won, lose) {
                    (true, false) if over => format!("Writes commit {n} for {batch} over the one that is there"),
                    (true, false) => format!("Writes commit {n}: {batch} at offsets {}", offsets(base)),
                    (true, true) => format!("Writes commit {n} for {batch}, but the answer gets lost"),
                    (false, _) => format!("Tries commit {n} for {batch}: the number is taken"),
                }
            }
            Step::Reply => {
                let j = Arc::make_mut(&mut self.jobs[job]);
                j.done = true;
                let s = &mut self.sent[j.who][j.i];
                match a.answers[0] {
                    Some(Answer::At(base)) => {
                        let late = s.acked.is_some();
                        s.acked.get_or_insert(base);
                        if late {
                            format!("Answers {batch} a second time. The producer ignores it")
                        } else {
                            format!("Answers the producer: {batch} is at offsets {}", offsets(base))
                        }
                    }
                    Some(Answer::Repeated) => {
                        s.acked.get_or_insert(SOMEWHERE);
                        format!("Answers that {batch} is a repeat. The producer takes it for stored")
                    }
                    _ => format!("Refuses {batch}: a batch before it is missing"),
                }
            }
        };
        let lane = 1 + a.engine;
        Arc::make_mut(&mut self.jobs[job]).append = a;
        (lane, text)
    }

    fn clean(&mut self) -> String {
        match self.cleaner {
            Cleaner::Bar { object, number } => {
                if self.put(number, Entry::Bar { object }) {
                    self.cleaner = Cleaner::Delete { object };
                    return format!("Writes commit {number}: upload {} is barred", object_name(object));
                }
                if self.in_log(object) {
                    self.cleaner = Cleaner::Off;
                    return format!("Number {number} is taken. Reads the log: upload {} is in use, so it stays", object_name(object));
                }
                let next = self.log.len() as u64;
                self.cleaner = Cleaner::Bar { object, number: next };
                format!(
                    "Number {number} is taken. Reads the log: upload {} is still unused, will try number {next}",
                    object_name(object)
                )
            }
            Cleaner::Delete { object } => {
                self.deleted.push(object);
                self.cleaner = Cleaner::Off;
                format!("Deletes upload {}", object_name(object))
            }
            Cleaner::Off | Cleaner::Ready => unreachable!("events() offers no such step"),
        }
    }

    /// The three promises: an acknowledged batch can be read at its offset, a batch is there once, batches keep their order.
    pub fn fault(&self) -> Option<Fault> {
        let mut seen: Vec<(i64, i32, i64)> = vec![];
        let mut readable = vec![];
        for e in &self.log {
            let Entry::Add { object, placed, .. } = &**e else { continue };
            for p in placed {
                seen.push((p.batch.producer, p.batch.seq, p.base));
                if !self.deleted.contains(object) {
                    readable.push((p.batch.producer, p.batch.seq, p.base));
                }
            }
        }
        for (who, all) in self.sent.iter().enumerate() {
            for (i, s) in all.iter().enumerate() {
                let seq = i as i32 * COUNT;
                if s.acked
                    .is_some_and(|base| !readable.iter().any(|r| (r.0, r.1) == (who as i64, seq) && (base == SOMEWHERE || r.2 == base)))
                {
                    return Some(Fault {
                        kind: Kind::Lost,
                        batch: name(who, i),
                    });
                }
            }
        }
        for (k, a) in seen.iter().enumerate() {
            for b in &seen[..k] {
                let batch = name(a.0 as usize, (a.1 / COUNT) as usize);
                if a.0 == b.0 && a.1 == b.1 {
                    return Some(Fault { kind: Kind::Twice, batch });
                }
                if a.0 == b.0 && a.1 < b.1 {
                    return Some(Fault { kind: Kind::OutOfOrder, batch });
                }
            }
        }
        None
    }

    pub fn cells(&self) -> Vec<Cell> {
        let cell = |(number, e): (usize, &Arc<Entry>)| match &**e {
            Entry::Bar { object } => Cell {
                number,
                text: "bar".into(),
                offsets: String::new(),
                object: format!("upload {}", object_name(*object)),
                deleted: false,
                acked: false,
            },
            Entry::Add { object, placed, .. } => {
                let p = &placed[0];
                let (who, i) = (p.batch.producer as usize, (p.batch.seq / COUNT) as usize);
                Cell {
                    number,
                    text: name(who, i),
                    offsets: offsets(p.base),
                    object: format!("upload {}", object_name(*object)),
                    deleted: self.deleted.contains(object),
                    acked: self.sent[who][i].acked.is_some_and(|base| base == SOMEWHERE || base == p.base),
                }
            }
        };
        self.log.iter().enumerate().map(cell).collect()
    }
}

#[derive(Clone, Debug, Serialize)]
pub struct Found {
    pub fault: Option<Fault>,
    pub steps: Vec<String>,
    pub states: usize,
    pub complete: bool,
}

/// Only what can still matter: a finished job keeps its upload and nothing else, and jobs are sorted.
fn essence(w: &World, h: &mut DefaultHasher) {
    (&w.log, &w.sent, w.retries, w.lost, &w.cleaner).hash(h);
    let mut jobs: Vec<&Job> = w.jobs.iter().map(|j| &**j).collect();
    jobs.sort_by_key(|j| j.append.object);
    for j in jobs {
        (j.append.object, j.done, w.deleted.contains(&j.append.object)).hash(h);
        if !j.done {
            j.append.essence(w.rules).hash(h);
        }
    }
}

fn key(w: &World) -> u128 {
    // Two differently seeded hashes instead of the state itself, to stay inside a small memory.
    let mut a = DefaultHasher::new();
    essence(w, &mut a);
    let mut b = DefaultHasher::new();
    0x9e37_79b9_7f4a_7c15_u64.hash(&mut b);
    essence(w, &mut b);
    (u128::from(a.finish()) << 64) | u128::from(b.finish())
}

/// Breadth first, so the first broken promise is also one with the fewest steps.
pub fn search(rules: Rules, setup: Setup, most: usize) -> Found {
    let first = World::new(rules, setup);
    let mut seen = HashSet::from([key(&first)]);
    let mut from: Vec<(u32, Event)> = vec![(0, Event::Clean)];
    let mut front = vec![(0u32, first)];
    while !front.is_empty() {
        let mut next = vec![];
        for (at, w) in front {
            for ev in w.events() {
                let mut n = w.clone();
                n.go(ev);
                if !seen.insert(key(&n)) {
                    continue;
                }
                from.push((at, ev));
                let id = (from.len() - 1) as u32;
                if let Some(fault) = n.fault() {
                    let mut steps = vec![];
                    let mut k = id;
                    while k != 0 {
                        steps.push(from[k as usize].1.code());
                        k = from[k as usize].0;
                    }
                    steps.reverse();
                    return Found {
                        fault: Some(fault),
                        steps,
                        states: from.len(),
                        complete: true,
                    };
                }
                if from.len() >= most {
                    return Found {
                        fault: None,
                        steps: vec![],
                        states: from.len(),
                        complete: false,
                    };
                }
                next.push((id, n));
            }
        }
        front = next;
    }
    Found {
        fault: None,
        steps: vec![],
        states: from.len(),
        complete: true,
    }
}

#[derive(Clone, Debug, Serialize)]
pub struct Walk {
    pub rows: Vec<Row>,
    pub log: Vec<Cell>,
    pub choices: Vec<Row>,
    pub fault: Option<Fault>,
    /// Steps that were not possible any more, for example because the rules changed.
    pub left_out: usize,
}

pub fn walk(rules: Rules, setup: Setup, steps: &[String]) -> Walk {
    let mut w = World::new(rules, setup);
    let mut rows = vec![];
    for s in steps {
        let Some(ev) = w.events().into_iter().find(|e| e.code() == *s) else { break };
        rows.extend(w.go(ev));
    }
    let choices = w.events().into_iter().filter_map(|ev| w.clone().go(ev)).collect();
    Walk {
        left_out: steps.len() - rows.len(),
        rows,
        log: w.cells(),
        choices,
        fault: w.fault(),
    }
}

/// Which rules, turned on, keep this order of events from breaking a promise: one rule if one is enough, or two.
pub fn cure(rules: Rules, setup: Setup, steps: &[String]) -> Vec<&'static str> {
    type Turn = fn(&mut Rules) -> &mut bool;
    let all: [(&str, Turn); 4] = [
        ("check_again", |r| &mut r.check_again),
        ("check_sequence", |r| &mut r.check_sequence),
        ("free_number", |r| &mut r.free_number),
        ("bar_first", |r| &mut r.bar_first),
    ];
    let off: Vec<_> = all.into_iter().filter(|(_, f)| !*f(&mut rules.clone())).collect();
    let holds = |pick: &[(&'static str, Turn)]| {
        let mut r = rules;
        pick.iter().for_each(|(_, f)| *f(&mut r) = true);
        walk(r, setup, steps).fault.is_none()
    };
    if let Some(one) = off.iter().find(|x| holds(&[**x])) {
        return vec![one.0];
    }
    for (i, a) in off.iter().enumerate() {
        if let Some(b) = off[i + 1..].iter().find(|b| holds(&[*a, **b])) {
            return vec![a.0, b.0];
        }
    }
    vec![]
}
