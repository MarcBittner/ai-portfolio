//! Real load on real engines: producers over TCP, broken connections, lost answers, an impatient cleaner.
//! At the end an engine that was not there before reads the log, and the result is compared with what was acknowledged.

use crate::commit::Rules;
use crate::engine::{self, PARTITIONS, Running, TOPIC, read_frame};
use crate::store::{Dice, Store, Weather};
use crate::wire::{self, Reader, Writer, code};
use serde::Serialize;
use std::collections::HashMap;
use std::io;
use std::sync::Arc;
use std::sync::atomic::Ordering::Relaxed;
use std::time::{Duration, Instant};
use tokio::io::AsyncWriteExt;
use tokio::net::{TcpListener, TcpStream};
use tokio::time::{sleep, timeout};

pub const ENGINES: usize = 3;
pub const PRODUCERS: usize = 6;
pub const BATCHES: usize = 40;
pub const RECORDS: usize = 5;
const AHEAD: usize = 3;
/// Between the two kinds of stall, so a producer moves on while its first engine is still at work.
const PATIENCE: Duration = Duration::from_millis(120);
const LONG_STALL: Duration = Duration::from_millis(250);
const SHORT_STALL: Duration = Duration::from_millis(80);
/// So many connections in a row without one answer, and a producer reports an error and stops.
const GIVE_UP: usize = 25;
/// Far too short for a real cleaner. A stalled upload is older than this.
const LEFTOVER_AGE: Duration = Duration::from_millis(40);
const MOST_TIME: Duration = Duration::from_secs(12);

const ROUGH: Weather = Weather {
    usual: Duration::from_millis(4),
    stall_one_in: 12,
    short: SHORT_STALL,
    long: LONG_STALL,
    lose_one_in: 15,
};

#[derive(Clone, Debug, Serialize, Default)]
pub struct Report {
    pub acknowledged: usize,
    pub not_acknowledged: usize,
    pub read_back: usize,
    pub lost: usize,
    pub twice: usize,
    pub out_of_order: usize,
    pub examples: Vec<String>,
    pub p50_ms: u64,
    pub p99_ms: u64,
    pub took_ms: u64,
    pub resent_batches: usize,
    pub broken_connections: usize,
    pub engines_killed: usize,
    pub lost_answers: u64,
    pub stalls: u64,
    pub cleaned: usize,
    pub commits: u64,
    pub taken: u64,
    pub puts: u64,
    pub gets: u64,
}

/// Acknowledged as a repeat, without an offset.
const SOMEWHERE: i64 = -1;

struct Sent {
    values: Vec<String>,
    partition: i32,
    first_try: Option<Instant>,
    offset: Option<i64>,
}

#[derive(Default)]
struct Tally {
    sent: Vec<Sent>,
    waits: Vec<Duration>,
    resent: usize,
    broken: usize,
}

pub struct Client {
    stream: TcpStream,
    next: i32,
}

impl Client {
    pub async fn open(port: u16) -> io::Result<Client> {
        let stream = TcpStream::connect(("127.0.0.1", port)).await?;
        stream.set_nodelay(true)?;
        Ok(Client { stream, next: 0 })
    }
    pub async fn send(&mut self, api: i16, version: i16, fill: impl FnOnce(&mut Writer)) -> io::Result<i32> {
        self.next += 1;
        let mut w = Writer::request(api, version, self.next);
        fill(&mut w);
        self.stream.write_all(&w.frame()).await?;
        Ok(self.next)
    }
    pub async fn receive(&mut self) -> io::Result<Vec<u8>> {
        read_frame(&mut self.stream).await
    }
    pub async fn ask(&mut self, api: i16, version: i16, fill: impl FnOnce(&mut Writer)) -> io::Result<Vec<u8>> {
        self.send(api, version, fill).await?;
        self.receive().await
    }
}

fn bad(e: wire::WireError) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, e.what)
}

pub async fn producer_id(port: u16) -> io::Result<i64> {
    let raw = Client::open(port)
        .await?
        .ask(wire::INIT_PRODUCER_ID, 0, |w| {
            w.null().i32(0);
        })
        .await?;
    let mut r = Reader::new(&raw);
    (|| {
        r.i32("correlation_id")?;
        r.i32("throttle")?;
        r.i16("error")?;
        r.i64("producer_id")
    })()
    .map_err(bad)
}

pub fn write_produce(w: &mut Writer, partition: i32, batch: &[u8]) {
    w.null()
        .i16(-1)
        .i32(10_000)
        .i32(1)
        .str(TOPIC)
        .i32(1)
        .i32(partition)
        .i32(batch.len() as i32)
        .raw(batch);
}

/// Error code and offset from an answer to a produce request of version 7 with one partition.
pub fn read_produce(raw: &[u8]) -> io::Result<(i16, i64)> {
    let mut r = Reader::new(raw);
    (|| {
        r.i32("correlation_id")?;
        r.i32("topics")?;
        r.string("topic")?;
        r.i32("partitions")?;
        r.i32("partition")?;
        Ok((r.i16("error")?, r.i64("base_offset")?))
    })()
    .map_err(bad)
}

async fn produce(me: usize, ports: Vec<u16>, dice: Arc<Dice>, until: Instant) -> Tally {
    let mut t = Tally::default();
    for b in 0..BATCHES {
        let values = (0..RECORDS).map(|r| format!("producer {me}, batch {b}, record {r}")).collect();
        t.sent.push(Sent {
            values,
            partition: (me % PARTITIONS as usize) as i32,
            first_try: None,
            offset: None,
        });
    }
    let mut at = me;
    let id = loop {
        match timeout(PATIENCE, producer_id(ports[at % ports.len()])).await {
            Ok(Ok(id)) => break id,
            _ if Instant::now() > until => return t,
            _ => at += 1,
        }
        sleep(Duration::from_millis(5)).await;
    };
    let (mut first, mut idle) = (0, 0);
    while first < BATCHES && idle < GIVE_UP && Instant::now() < until {
        let before = first;
        let _ = connection(&mut t, &mut first, id, ports[at % ports.len()], &dice).await;
        if first < BATCHES {
            t.broken += 1;
            idle = if first == before { idle + 1 } else { 0 };
            at += 1;
            sleep(Duration::from_millis(3)).await;
        }
    }
    t
}

/// Sends from the first batch without an answer on, until all are done or this connection is of no more use.
async fn connection(t: &mut Tally, first: &mut usize, id: i64, port: u16, dice: &Dice) -> io::Result<()> {
    let mut c = Client::open(port).await?;
    let mut next = *first;
    while *first < BATCHES {
        while next < BATCHES && next < *first + AHEAD {
            let s = &mut t.sent[next];
            if s.first_try.is_some() {
                t.resent += 1;
            }
            s.first_try.get_or_insert_with(Instant::now);
            let batch = wire::write_batch(id, 0, (next * RECORDS) as i32, &s.values);
            c.send(wire::PRODUCE, 7, |w| write_produce(w, s.partition, &batch)).await?;
            next += 1;
            if dice.one_in(20) {
                return Err(io::ErrorKind::ConnectionReset.into());
            }
        }
        let raw = timeout(PATIENCE, c.receive()).await.map_err(|_| io::ErrorKind::TimedOut)??;
        let (error, offset) = read_produce(&raw)?;
        match error {
            code::NONE => t.sent[*first].offset = Some(offset),
            // A client takes this for stored, although it does not learn where.
            code::DUPLICATE_SEQUENCE_NUMBER => t.sent[*first].offset = Some(SOMEWHERE),
            _ => return Err(io::ErrorKind::InvalidData.into()),
        }
        t.waits.extend(t.sent[*first].first_try.map(|x| x.elapsed()));
        *first += 1;
    }
    Ok(())
}

async fn engine_on(port: u16) -> io::Result<TcpListener> {
    for _ in 0..200 {
        if let Ok(l) = TcpListener::bind(("127.0.0.1", port)).await {
            return Ok(l);
        }
        sleep(Duration::from_millis(5)).await;
    }
    TcpListener::bind(("127.0.0.1", port)).await
}

pub async fn cluster(n: usize, store: &Arc<Store>, rules: Rules) -> io::Result<(Vec<Running>, Vec<u16>)> {
    let mut listeners = vec![];
    for _ in 0..n {
        listeners.push(TcpListener::bind(("127.0.0.1", 0)).await?);
    }
    let ports: Vec<u16> = listeners.iter().map(|l| l.local_addr().map(|a| a.port())).collect::<Result<_, _>>()?;
    let running = listeners
        .into_iter()
        .enumerate()
        .map(|(i, l)| engine::start(i as u8, l, ports.clone(), store.clone(), rules))
        .collect();
    Ok((running, ports))
}

/// All records of a partition with their offsets, read the way a consumer does.
pub async fn read_all(port: u16, partition: i32) -> io::Result<Vec<(i64, String)>> {
    let mut c = Client::open(port).await?;
    let mut out = vec![];
    let mut offset = 0;
    loop {
        let raw = c
            .ask(wire::FETCH, 5, |w| {
                w.i32(-1)
                    .i32(0)
                    .i32(1)
                    .i32(1 << 20)
                    .i8(0)
                    .i32(1)
                    .str(TOPIC)
                    .i32(1)
                    .i32(partition)
                    .i64(offset)
                    .i64(0)
                    .i32(256 << 10);
            })
            .await?;
        let mut r = Reader::new(&raw);
        let (error, high, len) = (|| {
            r.i32("correlation_id")?;
            r.i32("throttle")?;
            r.i32("topics")?;
            r.string("topic")?;
            r.i32("partitions")?;
            r.i32("partition")?;
            let error = r.i16("error")?;
            let high = r.i64("high_watermark")?;
            r.i64("last_stable_offset")?;
            r.i64("log_start_offset")?;
            r.i32("aborted")?;
            Ok((error, high, r.i32("records")?))
        })()
        .map_err(bad)?;
        if offset >= high {
            return Ok(out);
        }
        let mut data = &raw[r.pos()..];
        debug_assert_eq!(len as usize, data.len());
        if error != code::NONE || data.is_empty() {
            // The bytes behind this offset are gone. Look at the next one.
            offset += 1;
            continue;
        }
        while !data.is_empty() {
            let len = 12 + i32::from_be_bytes(data[8..12].try_into().unwrap()) as usize;
            let mut r = Reader::new(&data[..len]);
            let head = wire::batch(&mut r).map_err(bad)?;
            for (i, (_, value)) in wire::records(&mut r, head.count).map_err(bad)?.into_iter().enumerate() {
                out.push((head.base + i as i64, String::from_utf8_lossy(&value.unwrap_or_default()).into_owned()));
            }
            offset = head.base + i64::from(head.count);
            data = &data[len..];
        }
    }
}

pub async fn run(rules: Rules, seed: u64) -> io::Result<Report> {
    let start = Instant::now();
    let until = start + MOST_TIME;
    let store = Store::new(ROUGH, seed);
    let dice = Arc::new(Dice::new(seed ^ 0x5eed));
    let (mut engines, ports) = cluster(ENGINES, &store, rules).await?;
    let mut report = Report::default();

    let mut producers = tokio::task::JoinSet::new();
    for me in 0..PRODUCERS {
        producers.spawn(produce(me, ports.clone(), dice.clone(), until));
    }
    let mut tallies = vec![];
    let mut kills = [Duration::from_millis(300), Duration::from_millis(700)].into_iter().peekable();
    let mut tick = tokio::time::interval(Duration::from_millis(20));
    let mut gone: Vec<(u64, u64)> = vec![];
    // After the last answer, slow engines still get the time to finish what they began.
    let mut settled = None;
    while settled.is_none_or(|t: Instant| t.elapsed() < 2 * LONG_STALL) {
        tokio::select! {
            Some(t) = producers.join_next(), if !producers.is_empty() => {
                tallies.push(t.expect("a producer does not panic"));
                if producers.is_empty() { settled = Some(Instant::now()); }
            }
            _ = tick.tick() => {
                report.cleaned += engines[0].engine.clean(LEFTOVER_AGE).await;
                if kills.next_if(|k| start.elapsed() > *k).is_some() {
                    let i = 1 + report.engines_killed % (ENGINES - 1);
                    let old = engines.remove(i);
                    gone.push((old.engine.commits.load(Relaxed), old.engine.taken.load(Relaxed)));
                    drop(old);
                    // A new process gets a new number, because upload names are built from it.
                    let id = (ENGINES + report.engines_killed) as u8;
                    engines.insert(i, engine::start(id, engine_on(ports[i]).await?, ports.clone(), store.clone(), rules));
                    report.engines_killed += 1;
                }
            }
        }
    }
    let took = start.elapsed() - 2 * LONG_STALL;
    gone.extend(engines.iter().map(|e| (e.engine.commits.load(Relaxed), e.engine.taken.load(Relaxed))));
    drop(engines);

    let listener = TcpListener::bind(("127.0.0.1", 0)).await?;
    let port = listener.local_addr()?.port();
    let _reader = engine::start(99, listener, vec![port], store.clone(), rules);
    let mut log = vec![];
    for p in 0..PARTITIONS {
        log.push(read_all(port, p).await?);
    }

    let mut waits: Vec<Duration> = tallies.iter().flat_map(|t| t.waits.clone()).collect();
    waits.sort();
    let at = |part: usize| {
        waits
            .get((waits.len() * part / 100).min(waits.len().saturating_sub(1)))
            .map_or(0, |d| d.as_millis() as u64)
    };
    (report.p50_ms, report.p99_ms) = (at(50), at(99));
    report.took_ms = took.as_millis() as u64;
    report.resent_batches = tallies.iter().map(|t| t.resent).sum();
    report.broken_connections = tallies.iter().map(|t| t.broken).sum();
    report.commits = gone.iter().map(|g| g.0).sum();
    report.taken = gone.iter().map(|g| g.1).sum();
    let c = &store.counts;
    (report.lost_answers, report.stalls) = (c.lost_answers.load(Relaxed), c.stalls.load(Relaxed));
    (report.puts, report.gets) = (c.puts.load(Relaxed), c.gets.load(Relaxed));
    let sent: Vec<Sent> = tallies.into_iter().flat_map(|t| t.sent).collect();
    compare(&mut report, &sent, &log);
    Ok(report)
}

fn compare(report: &mut Report, sent: &[Sent], log: &[Vec<(i64, String)>]) {
    let mut places: HashMap<&str, Vec<i64>> = HashMap::new();
    for (offset, value) in log.iter().flatten() {
        places.entry(value).or_default().push(*offset);
        report.read_back += 1;
    }
    let mut say = |text: String| {
        if report.examples.len() < 6 {
            report.examples.push(text);
        }
    };
    let mut last: HashMap<&str, i64> = HashMap::new();
    for s in sent {
        for (i, v) in s.values.iter().enumerate() {
            let found = places.get(v.as_str()).map_or(&[][..], |f| f);
            match s.offset {
                None => report.not_acknowledged += 1,
                Some(SOMEWHERE) => {
                    report.acknowledged += 1;
                    if found.is_empty() {
                        report.lost += 1;
                        if i == 0 {
                            say(format!("Lost: \"{v}\" was acknowledged as a repeat and is not there"));
                        }
                    }
                }
                Some(base) => {
                    let o = base + i as i64;
                    report.acknowledged += 1;
                    if !found.contains(&o) {
                        report.lost += 1;
                        if i == 0 {
                            say(format!("Lost: \"{v}\" was acknowledged at offset {o} and is not there"));
                        }
                    }
                }
            }
            if let [a, b, ..] = found {
                report.twice += 1;
                if i == 0 {
                    say(format!("Twice: \"{v}\" is at offsets {a} and {b}"));
                }
            }
            if let Some(first) = found.first() {
                let who = v.split(',').next().unwrap_or(v);
                let before = last.entry(who).or_insert(-1);
                if first < before {
                    report.out_of_order += 1;
                    if i == 0 {
                        say(format!("Out of order: \"{v}\" is at offset {first}, before older records of its producer"));
                    }
                }
                *before = (*before).max(*first);
            }
        }
    }
}
