//! The Kafka wire protocol, the part that a producer and a reader need.
//! Every read is checked against what is left, because a length in a request is a claim by a stranger.

use serde::Serialize;

pub const PRODUCE: i16 = 0;
pub const FETCH: i16 = 1;
pub const LIST_OFFSETS: i16 = 2;
pub const METADATA: i16 = 3;
pub const API_VERSIONS: i16 = 18;
pub const INIT_PRODUCER_ID: i16 = 22;

/// Kind of request, its name, lowest and highest version spoken here.
pub const SPOKEN: [(i16, &str, i16, i16); 6] = [
    (PRODUCE, "Produce", 3, 7),
    (FETCH, "Fetch", 4, 6),
    (LIST_OFFSETS, "ListOffsets", 1, 3),
    (METADATA, "Metadata", 1, 4),
    (API_VERSIONS, "ApiVersions", 0, 3),
    (INIT_PRODUCER_ID, "InitProducerId", 0, 1),
];

pub mod code {
    pub const NONE: i16 = 0;
    pub const OFFSET_OUT_OF_RANGE: i16 = 1;
    pub const CORRUPT_MESSAGE: i16 = 2;
    pub const UNKNOWN_TOPIC_OR_PARTITION: i16 = 3;
    pub const REQUEST_TIMED_OUT: i16 = 7;
    pub const UNSUPPORTED_VERSION: i16 = 35;
    pub const INVALID_REQUEST: i16 = 42;
    pub const OUT_OF_ORDER_SEQUENCE_NUMBER: i16 = 45;
    pub const DUPLICATE_SEQUENCE_NUMBER: i16 = 46;
    pub const INVALID_PRODUCER_EPOCH: i16 = 47;
    pub const KAFKA_STORAGE_ERROR: i16 = 56;

    pub fn name(c: i16) -> &'static str {
        match c {
            NONE => "NONE",
            OFFSET_OUT_OF_RANGE => "OFFSET_OUT_OF_RANGE",
            CORRUPT_MESSAGE => "CORRUPT_MESSAGE",
            UNKNOWN_TOPIC_OR_PARTITION => "UNKNOWN_TOPIC_OR_PARTITION",
            REQUEST_TIMED_OUT => "REQUEST_TIMED_OUT",
            UNSUPPORTED_VERSION => "UNSUPPORTED_VERSION",
            INVALID_REQUEST => "INVALID_REQUEST",
            OUT_OF_ORDER_SEQUENCE_NUMBER => "OUT_OF_ORDER_SEQUENCE_NUMBER",
            DUPLICATE_SEQUENCE_NUMBER => "DUPLICATE_SEQUENCE_NUMBER",
            INVALID_PRODUCER_EPOCH => "INVALID_PRODUCER_EPOCH",
            KAFKA_STORAGE_ERROR => "KAFKA_STORAGE_ERROR",
            _ => "another error",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct WireError {
    pub at: usize,
    pub what: String,
}
type Res<T> = Result<T, WireError>;

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Field {
    pub at: usize,
    pub len: usize,
    pub name: String,
    pub value: String,
}

/// Reads big-endian fields. With `trace` on it also writes down where each one was.
pub struct Reader<'a> {
    buf: &'a [u8],
    pos: usize,
    trace: Option<Vec<Field>>,
    path: String,
}

macro_rules! number {
    ($name:ident, $t:ty) => {
        pub fn $name(&mut self, name: &str) -> Res<$t> {
            let at = self.pos;
            let raw = self.take(size_of::<$t>(), name)?;
            let v = <$t>::from_be_bytes(raw.try_into().unwrap());
            self.note(at, name, || v.to_string());
            Ok(v)
        }
    };
}

impl<'a> Reader<'a> {
    pub fn new(buf: &'a [u8]) -> Reader<'a> {
        Reader {
            buf,
            pos: 0,
            trace: None,
            path: String::new(),
        }
    }
    pub fn traced(buf: &'a [u8]) -> Reader<'a> {
        Reader {
            trace: Some(vec![]),
            ..Reader::new(buf)
        }
    }
    pub fn into_trace(self) -> Vec<Field> {
        self.trace.unwrap_or_default()
    }
    pub fn left(&self) -> usize {
        self.buf.len() - self.pos
    }
    pub fn pos(&self) -> usize {
        self.pos
    }

    fn fail<T>(&self, at: usize, what: impl Into<String>) -> Res<T> {
        Err(WireError { at, what: what.into() })
    }
    fn note(&mut self, at: usize, name: &str, value: impl FnOnce() -> String) {
        if let Some(t) = &mut self.trace {
            t.push(Field {
                at,
                len: self.pos - at,
                name: format!("{}{name}", self.path),
                value: value(),
            });
        }
    }
    fn take(&mut self, n: usize, name: &str) -> Res<&'a [u8]> {
        if n > self.left() {
            return self.fail(self.pos, format!("{}{name} needs {n} bytes, but {} are left", self.path, self.left()));
        }
        self.pos += n;
        Ok(&self.buf[self.pos - n..self.pos])
    }
    /// Runs `f` with field names under `part`.
    fn within<T>(&mut self, part: impl FnOnce() -> String, f: impl FnOnce(&mut Self) -> Res<T>) -> Res<T> {
        let before = self.path.len();
        if self.trace.is_some() {
            self.path.push_str(&part());
        }
        let out = f(self);
        if out.is_ok() {
            self.path.truncate(before);
        }
        out
    }

    number!(i8, i8);
    number!(i16, i16);
    number!(i32, i32);
    number!(i64, i64);
    number!(u32, u32);

    fn varuint(&mut self, name: &str) -> Res<u64> {
        let at = self.pos;
        let mut v = 0u64;
        for i in 0..10 {
            let b = self.take(1, name)?[0];
            if i == 9 && b > 1 {
                break;
            }
            v |= u64::from(b & 0x7f) << (7 * i);
            if b & 0x80 == 0 {
                return Ok(v);
            }
        }
        self.fail(at, format!("{}{name} is a variable-length number that does not end", self.path))
    }
    fn varint(&mut self, name: &str) -> Res<i64> {
        let v = self.varuint(name)?;
        Ok((v >> 1) as i64 ^ -((v & 1) as i64))
    }

    fn text(&mut self, at: usize, n: usize, name: &str) -> Res<String> {
        let raw = self.take(n, name)?;
        let Ok(s) = std::str::from_utf8(raw) else {
            return self.fail(at, format!("{}{name} is not UTF-8", self.path));
        };
        self.note(at, name, || format!("\"{s}\""));
        Ok(s.into())
    }
    pub fn nullable(&mut self, name: &str) -> Res<Option<String>> {
        let at = self.pos;
        let n = i16::from_be_bytes(self.take(2, name)?.try_into().unwrap());
        match n {
            -1 => {
                self.note(at, name, || "null".into());
                Ok(None)
            }
            0.. => self.text(at, n as usize, name).map(Some),
            _ => self.fail(at, format!("{}{name} has the length {n}", self.path)),
        }
    }
    pub fn string(&mut self, name: &str) -> Res<String> {
        let at = self.pos;
        match self.nullable(name)? {
            Some(s) => Ok(s),
            None => self.fail(at, format!("{}{name} is null", self.path)),
        }
    }
    fn compact_string(&mut self, name: &str) -> Res<String> {
        let at = self.pos;
        match self.varuint(name)? {
            0 => self.fail(at, format!("{}{name} is null", self.path)),
            n => self.text(at, usize::try_from(n - 1).unwrap_or(usize::MAX), name),
        }
    }
    fn tags(&mut self) -> Res<()> {
        let at = self.pos;
        let n = self.varuint("tagged fields")?;
        for _ in 0..n {
            self.varuint("tag")?;
            let len = self.varuint("tag size")?;
            self.take(usize::try_from(len).unwrap_or(usize::MAX), "tag data")?;
        }
        self.note(at, "tagged fields", || n.to_string());
        Ok(())
    }
    /// `None` is a null array. `least` is the size of the smallest possible item.
    fn array(&mut self, name: &str, least: usize) -> Res<Option<usize>> {
        let at = self.pos;
        let n = i32::from_be_bytes(self.take(4, name)?.try_into().unwrap());
        self.note(at, name, || {
            if n == -1 {
                "null".into()
            } else {
                format!("{n} item{}", if n == 1 { "" } else { "s" })
            }
        });
        match n {
            -1 => Ok(None),
            0.. if (n as usize).saturating_mul(least) <= self.left() => Ok(Some(n as usize)),
            _ => self.fail(at, format!("{}{name} claims {n} items, but {} bytes are left", self.path, self.left())),
        }
    }
    fn list<T>(&mut self, name: &str, least: usize, mut f: impl FnMut(&mut Self) -> Res<T>) -> Res<Vec<T>> {
        let n = self.array(name, least)?.unwrap_or(0);
        (0..n).map(|i| self.within(|| format!("{name}[{i}]."), &mut f)).collect()
    }
    /// A nullable byte field, as its place in the buffer.
    fn blob(&mut self, name: &str) -> Res<Option<std::ops::Range<usize>>> {
        let at = self.pos;
        let n = i32::from_be_bytes(self.take(4, name)?.try_into().unwrap());
        self.note(at, name, || if n == -1 { "null".into() } else { format!("{n} bytes") });
        match n {
            -1 => Ok(None),
            0.. => {
                let from = self.pos;
                self.take(n as usize, name)?;
                Ok(Some(from..self.pos))
            }
            _ => self.fail(at, format!("{}{name} has the length {n}", self.path)),
        }
    }
}

#[derive(Clone, Debug)]
pub struct Header {
    pub api: i16,
    pub version: i16,
    pub correlation: i32,
}

/// Partition and the place of its batch in the request.
pub type ProducePart = (i32, Option<std::ops::Range<usize>>);

#[derive(Clone, Debug)]
pub enum Body {
    ApiVersions,
    /// `None` asks for all topics.
    Metadata(Option<Vec<String>>),
    InitProducerId {
        transactional: bool,
    },
    Produce {
        acks: i16,
        transactional: bool,
        topics: Vec<(String, Vec<ProducePart>)>,
    },
    Fetch {
        max_wait: i32,
        max_bytes: i32,
        topics: Vec<(String, Vec<FetchPart>)>,
    },
    ListOffsets(Vec<(String, Vec<(i32, i64)>)>),
}

#[derive(Clone, Debug)]
pub struct FetchPart {
    pub partition: i32,
    pub offset: i64,
    pub max_bytes: i32,
}

pub fn api_name(api: i16) -> Option<&'static str> {
    SPOKEN.iter().find(|s| s.0 == api).map(|s| s.1)
}

pub fn spoken(h: &Header) -> bool {
    SPOKEN.iter().any(|s| s.0 == h.api && (s.2..=s.3).contains(&h.version))
}

/// The header of a request without its size field. The version decides how the rest is read, so it is checked by the caller.
pub fn header(r: &mut Reader) -> Res<Header> {
    let api = r.i16("api_key")?;
    let version = r.i16("api_version")?;
    let correlation = r.i32("correlation_id")?;
    Ok(Header { api, version, correlation })
}

pub fn body(r: &mut Reader, h: &Header) -> Res<Body> {
    let v = h.version;
    r.nullable("client_id")?;
    let body = match h.api {
        API_VERSIONS => {
            if v >= 3 {
                r.tags()?;
                r.compact_string("client_software_name")?;
                r.compact_string("client_software_version")?;
                r.tags()?;
            }
            Body::ApiVersions
        }
        METADATA => {
            let topics = match r.array("topics", 2)? {
                None => None,
                Some(n) => Some(
                    (0..n)
                        .map(|i| r.within(|| format!("topics[{i}]."), |r| r.string("name")))
                        .collect::<Res<Vec<_>>>()?,
                ),
            };
            if v >= 4 {
                r.i8("allow_auto_topic_creation")?;
            }
            Body::Metadata(topics)
        }
        INIT_PRODUCER_ID => {
            let transactional = r.nullable("transactional_id")?.is_some();
            r.i32("transaction_timeout_ms")?;
            Body::InitProducerId { transactional }
        }
        PRODUCE => {
            let transactional = r.nullable("transactional_id")?.is_some();
            let acks = r.i16("acks")?;
            r.i32("timeout_ms")?;
            let topics = r.list("topics", 6, |r| {
                Ok((r.string("name")?, r.list("partitions", 8, |r| Ok((r.i32("index")?, r.blob("records")?)))?))
            })?;
            Body::Produce { acks, transactional, topics }
        }
        FETCH => {
            r.i32("replica_id")?;
            let max_wait = r.i32("max_wait_ms")?;
            r.i32("min_bytes")?;
            let max_bytes = r.i32("max_bytes")?;
            r.i8("isolation_level")?;
            let topics = r.list("topics", 6, |r| {
                let name = r.string("name")?;
                let parts = r.list("partitions", 16, |r| {
                    let partition = r.i32("partition")?;
                    let offset = r.i64("fetch_offset")?;
                    if v >= 5 {
                        r.i64("log_start_offset")?;
                    }
                    Ok(FetchPart {
                        partition,
                        offset,
                        max_bytes: r.i32("partition_max_bytes")?,
                    })
                })?;
                Ok((name, parts))
            })?;
            Body::Fetch { max_wait, max_bytes, topics }
        }
        LIST_OFFSETS => {
            r.i32("replica_id")?;
            if v >= 2 {
                r.i8("isolation_level")?;
            }
            Body::ListOffsets(r.list("topics", 6, |r| {
                Ok((r.string("name")?, r.list("partitions", 12, |r| Ok((r.i32("partition")?, r.i64("timestamp")?)))?))
            })?)
        }
        other => return r.fail(0, format!("api_key {other} is not spoken here")),
    };
    if r.left() > 0 {
        return r.fail(r.pos, format!("{} bytes follow the end of the request", r.left()));
    }
    Ok(body)
}

/// The header of a record batch, format 2.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BatchHeader {
    pub base: i64,
    pub attributes: i16,
    pub producer: i64,
    pub epoch: i16,
    pub seq: i32,
    pub count: i32,
}

/// Bytes of a batch in front of its records.
pub const BATCH_HEAD: usize = 61;

pub fn batch(r: &mut Reader) -> Res<BatchHeader> {
    let start = r.pos;
    let base = r.i64("base_offset")?;
    let len_at = r.pos;
    let len = r.i32("batch_length")?;
    if len < (BATCH_HEAD - 12) as i32 || len as usize != r.left() {
        return r.fail(len_at, format!("{}batch_length is {len}, but {} bytes follow", r.path, r.left()));
    }
    r.i32("partition_leader_epoch")?;
    let magic_at = r.pos;
    let magic = r.i8("magic")?;
    if magic != 2 {
        return r.fail(magic_at, format!("{}magic is {magic}. Only record format 2 is read", r.path));
    }
    let crc_at = r.pos;
    let crc = r.u32("crc")?;
    let sum = crc32c::crc32c(&r.buf[r.pos..]);
    if crc != sum {
        return r.fail(crc_at, format!("{}crc is {crc:08x}, but the bytes after it give {sum:08x}", r.path));
    }
    let attributes = r.i16("attributes")?;
    let last_at = r.pos;
    let last = r.i32("last_offset_delta")?;
    r.i64("base_timestamp")?;
    r.i64("max_timestamp")?;
    let producer = r.i64("producer_id")?;
    let epoch = r.i16("producer_epoch")?;
    let seq_at = r.pos;
    let seq = r.i32("base_sequence")?;
    let count_at = r.pos;
    let count = r.i32("records_count")?;
    // Each record takes at least 7 bytes. Compressed records are not opened, so their count stays a claim.
    if count < 1 || (attributes & 7 == 0 && (count as usize).saturating_mul(7) > r.left()) {
        return r.fail(count_at, format!("{}records_count is {count}, but {} bytes follow", r.path, r.left()));
    }
    if last != count - 1 {
        return r.fail(last_at, format!("{}last_offset_delta is {last}, but there are {count} records", r.path));
    }
    if producer >= 0 && (seq < 0 || epoch < 0) {
        return r.fail(seq_at, format!("{}a batch of producer {producer} needs an epoch and a sequence", r.path));
    }
    debug_assert_eq!(r.pos - start, BATCH_HEAD);
    Ok(BatchHeader {
        base,
        attributes,
        producer,
        epoch,
        seq,
        count,
    })
}

pub type Record = (Option<Vec<u8>>, Option<Vec<u8>>);

/// Keys and values of an uncompressed batch.
pub fn records(r: &mut Reader, count: i32) -> Res<Vec<Record>> {
    let mut out = vec![];
    for i in 0..count {
        let rec = r.within(
            || format!("records[{i}]."),
            |r| {
                let at = r.pos;
                let len = r.varint("length")?;
                let Some(end) = usize::try_from(len).ok().filter(|l| *l <= r.left()).map(|l| r.pos + l) else {
                    return r.fail(at, format!("{}length is {len}, but {} bytes are left", r.path, r.left()));
                };
                r.i8("attributes")?;
                r.varint("timestamp_delta")?;
                let delta = r.varint("offset_delta")?;
                if delta != i64::from(i) {
                    return r.fail(at, format!("{}offset_delta is {delta}, expected {i}", r.path));
                }
                let part = |r: &mut Reader, name: &str| -> Res<Option<Vec<u8>>> {
                    let at = r.pos;
                    let n = r.varint(name)?;
                    if n == -1 {
                        r.note(at, name, || "null".into());
                        return Ok(None);
                    }
                    let raw = r.take(usize::try_from(n).unwrap_or(usize::MAX), name)?;
                    r.note(at, name, || show(raw));
                    Ok(Some(raw.to_vec()))
                };
                let key = part(r, "key")?;
                let value = part(r, "value")?;
                let headers = r.varint("headers")?;
                for _ in 0..headers {
                    part(r, "header_key")?;
                    part(r, "header_value")?;
                }
                if r.pos != end {
                    return r.fail(
                        at,
                        format!("{}length is {len}, but its fields take {} bytes", r.path, r.pos as i64 - (end as i64 - len)),
                    );
                }
                Ok((key, value))
            },
        )?;
        out.push(rec);
    }
    if r.left() > 0 {
        return r.fail(r.pos, format!("{} bytes follow the last record", r.left()));
    }
    Ok(out)
}

fn show(raw: &[u8]) -> String {
    match std::str::from_utf8(raw) {
        Ok(s) if !s.chars().any(char::is_control) => format!("\"{}\"", s.chars().take(80).collect::<String>()),
        _ => format!("{} bytes", raw.len()),
    }
}

#[derive(Default)]
pub struct Writer(pub Vec<u8>);

impl Writer {
    /// Starts a frame. `frame` fills in the size.
    pub fn framed() -> Writer {
        Writer(vec![0; 4])
    }
    pub fn frame(mut self) -> Vec<u8> {
        let n = (self.0.len() - 4) as i32;
        self.0[..4].copy_from_slice(&n.to_be_bytes());
        self.0
    }
    pub fn i8(&mut self, v: i8) -> &mut Self {
        self.raw(&v.to_be_bytes())
    }
    pub fn i16(&mut self, v: i16) -> &mut Self {
        self.raw(&v.to_be_bytes())
    }
    pub fn i32(&mut self, v: i32) -> &mut Self {
        self.raw(&v.to_be_bytes())
    }
    pub fn i64(&mut self, v: i64) -> &mut Self {
        self.raw(&v.to_be_bytes())
    }
    pub fn raw(&mut self, b: &[u8]) -> &mut Self {
        self.0.extend_from_slice(b);
        self
    }
    pub fn str(&mut self, s: &str) -> &mut Self {
        self.i16(s.len() as i16).raw(s.as_bytes())
    }
    pub fn null(&mut self) -> &mut Self {
        self.i16(-1)
    }
    pub fn varuint(&mut self, mut v: u64) -> &mut Self {
        while v > 0x7f {
            self.0.push(v as u8 | 0x80);
            v >>= 7;
        }
        self.0.push(v as u8);
        self
    }
    pub fn varint(&mut self, v: i64) -> &mut Self {
        self.varuint(((v << 1) ^ (v >> 63)) as u64)
    }
    pub fn list<T>(&mut self, items: &[T], mut f: impl FnMut(&mut Self, &T)) -> &mut Self {
        self.i32(items.len() as i32);
        items.iter().for_each(|i| f(self, i));
        self
    }
    /// The start of a request.
    pub fn request(api: i16, version: i16, correlation: i32) -> Writer {
        let mut w = Writer::framed();
        w.i16(api).i16(version).i32(correlation).str("racelab");
        w
    }
}

/// An uncompressed batch as a producer sends it.
pub fn write_batch(producer: i64, epoch: i16, seq: i32, values: &[String]) -> Vec<u8> {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |d| d.as_millis() as i64);
    let mut tail = Writer::default();
    tail.i16(0)
        .i32(values.len() as i32 - 1)
        .i64(now)
        .i64(now)
        .i64(producer)
        .i16(epoch)
        .i32(seq)
        .i32(values.len() as i32);
    for (i, v) in values.iter().enumerate() {
        let mut rec = Writer::default();
        rec.i8(0)
            .varint(0)
            .varint(i as i64)
            .varint(-1)
            .varint(v.len() as i64)
            .raw(v.as_bytes())
            .varint(0);
        tail.varint(rec.0.len() as i64).raw(&rec.0);
    }
    let mut w = Writer::default();
    w.i64(0)
        .i32((tail.0.len() + 9) as i32)
        .i32(-1)
        .i8(2)
        .raw(&crc32c::crc32c(&tail.0).to_be_bytes())
        .raw(&tail.0);
    w.0
}

/// Puts the real offset into a stored batch. The checksum does not cover this field.
pub fn set_base(batch: &mut [u8], base: i64) {
    batch[..8].copy_from_slice(&base.to_be_bytes());
}
