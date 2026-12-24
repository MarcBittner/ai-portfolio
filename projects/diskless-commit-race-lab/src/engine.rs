//! A stateless engine: a Kafka endpoint that keeps nothing it could not read back from object storage.

use crate::commit::{Answer, Append, Batch, Entry, ObjectId, Rules, Step, View};
use crate::store::{PutNew, Store, numbered};
use crate::wire::{self, Body, Header, Reader, Writer, code};
use std::io;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::{Duration, Instant};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{Mutex, mpsc, oneshot};
use tokio::task::JoinSet;
use tokio::time::{sleep, timeout};

pub const TOPIC: &str = "orders";
pub const PARTITIONS: i32 = 2;
const MOST_FRAME: usize = 4 << 20;
/// Batches that arrive within this time share one upload.
const GATHER: Duration = Duration::from_millis(4);
/// A round of the cleaner stops after so many leftovers.
const MOST_CLEANED: usize = 20;
const GATHER_BYTES: usize = 1 << 20;

pub struct Engine {
    id: u8,
    store: Arc<Store>,
    rules: Rules,
    view: Mutex<View>,
    peers: Vec<u16>,
    uploads: AtomicU64,
    queue: mpsc::Sender<Wanted>,
    pub commits: AtomicU64,
    pub taken: AtomicU64,
}

struct Wanted {
    batch: Batch,
    bytes: Vec<u8>,
    answer: oneshot::Sender<Answer>,
}

/// Keeps the engine's tasks. Dropping it stops them, as a killed process would.
pub struct Running {
    pub engine: Arc<Engine>,
    _tasks: JoinSet<()>,
}

pub fn start(id: u8, listener: TcpListener, peers: Vec<u16>, store: Arc<Store>, rules: Rules) -> Running {
    let (queue, wanted) = mpsc::channel(256);
    let engine = Arc::new(Engine {
        id,
        store,
        rules,
        view: Mutex::new(View::new(id, rules)),
        peers,
        uploads: AtomicU64::new(0),
        queue,
        commits: AtomicU64::new(0),
        taken: AtomicU64::new(0),
    });
    let mut tasks = JoinSet::new();
    tasks.spawn(engine.clone().appends(wanted));
    tasks.spawn(engine.clone().accept(listener));
    Running { engine, _tasks: tasks }
}

fn data_key(o: ObjectId) -> String {
    numbered("data/", o)
}

impl Engine {
    async fn accept(self: Arc<Self>, listener: TcpListener) {
        let mut open = JoinSet::new();
        loop {
            tokio::select! {
                got = listener.accept() => match got {
                    Ok((s, _)) if open.len() < 256 => { open.spawn(self.clone().serve(s)); }
                    Ok(_) => {}
                    Err(_) => sleep(Duration::from_millis(20)).await,
                },
                Some(_) = open.join_next(), if !open.is_empty() => {}
            }
        }
    }

    /// Reads requests one after the other. Produce answers are waited for by the writer half, so a client may send ahead.
    async fn serve(self: Arc<Self>, stream: TcpStream) {
        let _ = stream.set_nodelay(true);
        let (mut read, mut write) = stream.into_split();
        let (tx, mut rx) = mpsc::channel::<oneshot::Receiver<Option<Vec<u8>>>>(16);
        let writer = async move {
            while let Some(next) = rx.recv().await {
                match next.await {
                    Ok(Some(bytes)) => {
                        if write.write_all(&bytes).await.is_err() {
                            return;
                        }
                    }
                    Ok(None) => {}
                    Err(_) => return,
                }
            }
        };
        let reader = async move {
            let mut work = JoinSet::new();
            while let Ok(frame) = read_frame(&mut read).await {
                let (done, later) = oneshot::channel();
                if tx.send(later).await.is_err() {
                    return;
                }
                match self.take_in(frame).await {
                    Some(reply) => {
                        work.spawn(async move {
                            let _ = done.send(reply.wait().await);
                        });
                    }
                    None => return,
                }
                while work.try_join_next().is_some() {}
            }
        };
        tokio::join!(writer, reader);
    }

    /// Parses a request and puts its batches into the queue, in the order of arrival. `None` closes the connection.
    async fn take_in(self: &Arc<Self>, frame: Vec<u8>) -> Option<Reply> {
        let mut r = Reader::new(&frame);
        let h = wire::header(&mut r).ok()?;
        if !wire::spoken(&h) {
            // A client that is newer than this engine learns the versions from an answer in format 0.
            return (h.api == wire::API_VERSIONS).then(|| Reply::Now(Some(versions(&h, code::UNSUPPORTED_VERSION))));
        }
        let body = wire::body(&mut r, &h).ok()?;
        Some(match body {
            Body::ApiVersions => Reply::Now(Some(versions(&h, code::NONE))),
            Body::Metadata(topics) => Reply::Now(Some(self.metadata(&h, topics))),
            Body::Produce { acks, transactional, topics } => Reply::Produce {
                h,
                acks,
                topics: self.queue_up(&frame, transactional, topics).await,
            },
            other => Reply::Task(self.clone(), h, other),
        })
    }

    async fn queue_up(&self, frame: &[u8], transactional: bool, topics: Vec<(String, Vec<wire::ProducePart>)>) -> Vec<(String, Vec<(i32, Pending)>)> {
        let mut out = vec![];
        for (name, parts) in topics {
            let mut all = vec![];
            for (p, range) in parts {
                let pending = if name != TOPIC || !(0..PARTITIONS).contains(&p) {
                    Pending::Refused(code::UNKNOWN_TOPIC_OR_PARTITION)
                } else if transactional {
                    Pending::Refused(code::INVALID_REQUEST)
                } else {
                    match range.map(|r| &frame[r]) {
                        None => Pending::Refused(code::INVALID_REQUEST),
                        Some(raw) => match check_batch(raw) {
                            Err(c) => Pending::Refused(c),
                            Ok(b) => {
                                let (answer, later) = oneshot::channel();
                                let batch = Batch {
                                    partition: p,
                                    producer: b.producer,
                                    epoch: b.epoch,
                                    seq: b.seq,
                                    count: b.count,
                                    at: 0,
                                    len: raw.len(),
                                };
                                let _ = self
                                    .queue
                                    .send(Wanted {
                                        batch,
                                        bytes: raw.to_vec(),
                                        answer,
                                    })
                                    .await;
                                Pending::Waits(later)
                            }
                        },
                    }
                };
                all.push((p, pending));
            }
            out.push((name, all));
        }
        out
    }

    /// Gathers batches and brings them into the log, one upload after the other.
    async fn appends(self: Arc<Self>, mut wanted: mpsc::Receiver<Wanted>) {
        while let Some(first) = wanted.recv().await {
            let mut all = vec![first];
            let mut bytes = all[0].bytes.len();
            let until = Instant::now() + GATHER;
            while bytes < GATHER_BYTES {
                match timeout(until.saturating_duration_since(Instant::now()), wanted.recv()).await {
                    Ok(Some(w)) => {
                        bytes += w.bytes.len();
                        all.push(w);
                    }
                    _ => break,
                }
            }
            let mut data = Vec::with_capacity(bytes);
            let batches = all
                .iter()
                .map(|w| {
                    let b = Batch {
                        at: data.len(),
                        ..w.batch.clone()
                    };
                    data.extend_from_slice(&w.bytes);
                    b
                })
                .collect();
            let answers = self.append(batches, data).await;
            for (w, a) in all.into_iter().zip(answers) {
                let _ = w.answer.send(a);
            }
        }
    }

    /// The same steps as in the race finder, with real input and output in between.
    async fn append(&self, batches: Vec<Batch>, data: Vec<u8>) -> Vec<Answer> {
        let mut a = Append::new(self.id, self.new_object(), batches);
        loop {
            match a.step {
                Step::Upload => {
                    self.store.put(&data_key(a.object), data.clone()).await;
                    a.uploaded();
                }
                Step::Read => {
                    let view = self.read_log().await;
                    a.read(&view, self.rules, || self.new_object());
                }
                Step::Put => {
                    let won = self.commit(a.number, &a.entry()).await;
                    let count = if won { &self.commits } else { &self.taken };
                    count.fetch_add(1, Relaxed);
                    a.put(won);
                }
                Step::Reply => return a.answers.into_iter().map(|x| x.unwrap_or(Answer::Repeated)).collect(),
            }
        }
    }

    fn new_object(&self) -> ObjectId {
        (u64::from(self.id) << 40) | self.uploads.fetch_add(1, Relaxed)
    }

    async fn read_log(&self) -> tokio::sync::MutexGuard<'_, View> {
        let mut view = self.view.lock().await;
        for raw in self.store.tail("commit/", view.tip).await {
            let e: Entry = serde_json::from_slice(&raw).expect("commit objects are written by engines only");
            view.apply(&e);
        }
        view
    }

    async fn commit(&self, number: u64, e: &Entry) -> bool {
        let (key, raw) = (numbered("commit/", number), serde_json::to_vec(e).expect("an entry is plain data"));
        if self.rules.free_number {
            self.store.put_new(&key, raw).await == PutNew::Created
        } else {
            self.store.put(&key, raw).await;
            true
        }
    }

    /// One round of the cleaner: deletes uploads that no commit names and that are older than `age`.
    pub async fn clean(&self, age: Duration) -> usize {
        let mut gone = 0;
        let old = self.store.older("data/", age).await;
        let unused: Vec<(String, ObjectId)> = {
            let v = self.read_log().await;
            let id = |key: String| key["data/".len()..].parse().ok().map(|o| (key, o));
            old.into_iter().filter_map(id).filter(|(_, o)| !v.used.contains(o)).take(MOST_CLEANED).collect()
        };
        for (key, object) in unused {
            let barred = loop {
                let (used, barred, tip) = {
                    let v = self.read_log().await;
                    (v.used.contains(&object), v.barred.contains(&object), v.tip)
                };
                if used || barred || !self.rules.bar_first {
                    break !used;
                }
                self.commit(tip, &Entry::Bar { object }).await;
            };
            if barred {
                self.store.delete(&key).await;
                gone += 1;
            }
        }
        gone
    }

    fn metadata(&self, h: &Header, topics: Option<Vec<String>>) -> Vec<u8> {
        let mut w = reply(h);
        let ids: Vec<i32> = (0..self.peers.len() as i32).collect();
        if h.version >= 3 {
            w.i32(0);
        }
        w.list(&ids, |w, id| {
            w.i32(*id).str("127.0.0.1").i32(i32::from(self.peers[*id as usize])).null();
        });
        if h.version >= 2 {
            w.str("racelab");
        }
        w.i32(0);
        let names = topics.unwrap_or_else(|| vec![TOPIC.into()]);
        w.list(&names, |w, name| {
            let known = name == TOPIC;
            w.i16(if known { code::NONE } else { code::UNKNOWN_TOPIC_OR_PARTITION }).str(name).i8(0);
            let parts: Vec<i32> = if known { (0..PARTITIONS).collect() } else { vec![] };
            w.list(&parts, |w, p| {
                // A client insists on one leader per partition. Any engine would do.
                let leader = p % self.peers.len() as i32;
                w.i16(code::NONE).i32(*p).i32(leader);
                w.list(&[leader], |w, x| {
                    w.i32(*x);
                })
                .list(&[leader], |w, x| {
                    w.i32(*x);
                });
            });
        });
        w.frame()
    }

    async fn init_producer(&self, h: &Header, transactional: bool) -> Vec<u8> {
        let mut w = reply(h);
        w.i32(0);
        if transactional {
            w.i16(code::INVALID_REQUEST).i64(-1).i16(-1);
            return w.frame();
        }
        // The number is taken the same way as a commit number. A lost answer wastes one, which is harmless.
        let mut n = 0;
        while self.store.put_new(&numbered("producer/", n), vec![]).await != PutNew::Created {
            n += 1;
        }
        w.i16(code::NONE).i64(n as i64).i16(0);
        w.frame()
    }

    async fn list_offsets(&self, h: &Header, topics: Vec<(String, Vec<(i32, i64)>)>) -> Vec<u8> {
        let view = self.read_log().await;
        let mut w = reply(h);
        if h.version >= 2 {
            w.i32(0);
        }
        w.list(&topics, |w, (name, parts)| {
            w.str(name).list(parts, |w, (p, time)| {
                let known = name == TOPIC && (0..PARTITIONS).contains(p);
                let (c, offset) = match time {
                    _ if !known => (code::UNKNOWN_TOPIC_OR_PARTITION, -1),
                    -1 => (code::NONE, view.next_offset(*p)),
                    -2 => (code::NONE, 0),
                    _ => (code::INVALID_REQUEST, -1),
                };
                w.i32(*p).i16(c).i64(-1).i64(offset);
            });
        });
        w.frame()
    }

    async fn fetch(&self, h: &Header, max_wait: i32, max_bytes: i32, topics: Vec<(String, Vec<wire::FetchPart>)>) -> Vec<u8> {
        let until = Instant::now() + Duration::from_millis(max_wait.clamp(0, 30_000) as u64);
        loop {
            let mut any = false;
            let mut room = max_bytes.max(0) as usize;
            let mut w = reply(h);
            w.i32(0).i32(topics.len() as i32);
            for (name, parts) in &topics {
                w.str(name).i32(parts.len() as i32);
                for p in parts {
                    let (c, high, data) = self.read_partition(name, p, &mut room, !any).await;
                    any |= c != code::NONE || !data.is_empty();
                    w.i32(p.partition).i16(c).i64(high).i64(high);
                    if h.version >= 5 {
                        w.i64(0);
                    }
                    w.i32(-1).i32(data.len() as i32).raw(&data);
                }
            }
            if any || Instant::now() >= until {
                return w.frame();
            }
            sleep(Duration::from_millis(15)).await;
        }
    }

    /// Reads the log to its tip first, so a reader sees what any engine has acknowledged.
    async fn read_partition(&self, topic: &str, p: &wire::FetchPart, room: &mut usize, first: bool) -> (i16, i64, Vec<u8>) {
        if topic != TOPIC || !(0..PARTITIONS).contains(&p.partition) {
            return (code::UNKNOWN_TOPIC_OR_PARTITION, -1, vec![]);
        }
        let (high, found) = {
            let v = self.read_log().await;
            let mut found = vec![];
            let mut at = p.offset;
            let mut left = (*room).min(p.max_bytes.max(0) as usize);
            while let Some(b) = v.find(p.partition, at) {
                // The first batch is sent even if it is too large, or the reader would never get past it.
                if b.len > left && !(first && found.is_empty()) {
                    break;
                }
                left = left.saturating_sub(b.len);
                at = b.base + i64::from(b.count);
                found.push(b.clone());
            }
            (v.next_offset(p.partition), found)
        };
        if p.offset < 0 || p.offset > high {
            return (code::OFFSET_OUT_OF_RANGE, high, vec![]);
        }
        let mut data = vec![];
        for b in found {
            let Some(mut raw) = self.store.get(&data_key(b.object), b.at..b.at + b.len).await else {
                if data.is_empty() {
                    return (code::KAFKA_STORAGE_ERROR, high, vec![]);
                }
                break;
            };
            wire::set_base(&mut raw, b.base);
            data.extend(raw);
        }
        *room = room.saturating_sub(data.len());
        (code::NONE, high, data)
    }
}

enum Pending {
    Refused(i16),
    Waits(oneshot::Receiver<Answer>),
}

enum Reply {
    Now(Option<Vec<u8>>),
    Produce {
        h: Header,
        acks: i16,
        topics: Vec<(String, Vec<(i32, Pending)>)>,
    },
    Task(Arc<Engine>, Header, Body),
}

impl Reply {
    async fn wait(self) -> Option<Vec<u8>> {
        match self {
            Reply::Now(r) => r,
            Reply::Task(e, h, body) => match body {
                Body::InitProducerId { transactional } => Some(e.init_producer(&h, transactional).await),
                Body::ListOffsets(topics) => Some(e.list_offsets(&h, topics).await),
                Body::Fetch { max_wait, max_bytes, topics } => Some(e.fetch(&h, max_wait, max_bytes, topics).await),
                _ => None,
            },
            Reply::Produce { h, acks, topics } => {
                let mut w = reply(&h);
                w.i32(topics.len() as i32);
                for (name, parts) in topics {
                    w.str(&name).i32(parts.len() as i32);
                    for (p, pending) in parts {
                        let (c, base) = match pending {
                            Pending::Refused(c) => (c, -1),
                            Pending::Waits(rx) => match rx.await {
                                Ok(Answer::At(base)) => (code::NONE, base),
                                Ok(Answer::Repeated) => (code::DUPLICATE_SEQUENCE_NUMBER, -1),
                                Ok(Answer::Gap) => (code::OUT_OF_ORDER_SEQUENCE_NUMBER, -1),
                                Ok(Answer::Fenced) => (code::INVALID_PRODUCER_EPOCH, -1),
                                Err(_) => (code::REQUEST_TIMED_OUT, -1),
                            },
                        };
                        w.i32(p).i16(c).i64(base).i64(-1);
                        if h.version >= 5 {
                            w.i64(0);
                        }
                    }
                }
                w.i32(0);
                (acks != 0).then(|| w.frame())
            }
        }
    }
}

fn reply(h: &Header) -> Writer {
    let mut w = Writer::framed();
    w.i32(h.correlation);
    w
}

fn versions(h: &Header, c: i16) -> Vec<u8> {
    let mut w = reply(h);
    w.i16(c);
    let v = if c == code::NONE { h.version } else { 0 };
    if v >= 3 {
        w.varuint(wire::SPOKEN.len() as u64 + 1);
        for (api, _, low, high) in wire::SPOKEN {
            w.i16(api).i16(low).i16(high).varuint(0);
        }
        w.i32(0).varuint(0);
    } else {
        w.list(&wire::SPOKEN, |w, (api, _, low, high)| {
            w.i16(*api).i16(*low).i16(*high);
        });
        if v >= 1 {
            w.i32(0);
        }
    }
    w.frame()
}

fn check_batch(raw: &[u8]) -> Result<wire::BatchHeader, i16> {
    let mut r = Reader::new(raw);
    let b = wire::batch(&mut r).map_err(|_| code::CORRUPT_MESSAGE)?;
    // Bits 4 and 5 mark transactions and control records, which are not spoken here.
    if b.attributes & 0x30 != 0 {
        return Err(code::INVALID_REQUEST);
    }
    if b.attributes & 7 == 0 {
        wire::records(&mut r, b.count).map_err(|_| code::CORRUPT_MESSAGE)?;
    }
    Ok(b)
}

pub async fn read_frame(s: &mut (impl AsyncReadExt + Unpin)) -> io::Result<Vec<u8>> {
    let n = s.read_i32().await?;
    let n = usize::try_from(n).ok().filter(|n| *n <= MOST_FRAME).ok_or(io::ErrorKind::InvalidData)?;
    // Memory grows with what arrives, not with what the size field claims.
    let mut buf = Vec::with_capacity(n.min(64 << 10));
    s.take(n as u64).read_to_end(&mut buf).await?;
    if buf.len() < n { Err(io::ErrorKind::UnexpectedEof.into()) } else { Ok(buf) }
}
