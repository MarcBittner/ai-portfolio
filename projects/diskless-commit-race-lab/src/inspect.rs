//! Explains the bytes of one request, and asks a real engine what it says to them.

use crate::commit::Rules;
use crate::engine::{TOPIC, read_frame};
use crate::load::{cluster, read_produce, write_produce};
use crate::store::{Store, Weather};
use crate::wire::{self, Body, Field, Reader, WireError, Writer, code};
use serde::Serialize;
use std::time::Duration;
use tokio::io::AsyncWriteExt;
use tokio::net::TcpStream;
use tokio::time::timeout;

pub const MOST_BYTES: usize = 64 << 10;

#[derive(Debug, Serialize)]
pub struct Told {
    pub title: String,
    pub bytes: usize,
    pub fields: Vec<Field>,
    pub error: Option<WireError>,
    pub engine: String,
    pub answer: String,
}

/// Accepts what people paste: spaces, line ends, `0x`, `\x` and commas are skipped.
pub fn parse_hex(text: &str) -> Result<Vec<u8>, String> {
    let clean = text.replace("0x", " ").replace("\\x", " ");
    let digits: Vec<u8> = clean.bytes().filter(|b| !b.is_ascii_whitespace() && *b != b',').collect();
    if let Some(odd) = digits.iter().find(|b| !b.is_ascii_hexdigit()) {
        return Err(format!(
            "Only hexadecimal digits are read, and there is a \"{}\".",
            char::from(*odd).escape_default()
        ));
    }
    if digits.is_empty() {
        return Err("Paste the bytes of a request as hexadecimal digits.".into());
    }
    if digits.len() % 2 == 1 {
        return Err("The number of hexadecimal digits is odd, so half a byte is missing.".into());
    }
    if digits.len() / 2 > MOST_BYTES {
        return Err("At most 65,536 bytes.".into());
    }
    let nibble = |b: u8| char::from(b).to_digit(16).unwrap_or(0) as u8;
    Ok(digits.chunks(2).map(|c| nibble(c[0]) << 4 | nibble(c[1])).collect())
}

pub async fn explain(mut raw: Vec<u8>) -> Told {
    // The size field in front is optional, because some tools leave it out.
    let sized = raw.len() >= 4 && raw[..4] == ((raw.len() - 4) as i32).to_be_bytes();
    let mut fields = vec![];
    if sized {
        fields.push(Field {
            at: 0,
            len: 4,
            name: "size".into(),
            value: (raw.len() - 4).to_string(),
        });
        raw.drain(..4);
    }
    let shift = if sized { 4 } else { 0 };
    let mut r = Reader::traced(&raw);
    let (mut title, mut error, mut batches) = ("Not a request".to_string(), None, vec![]);
    match wire::header(&mut r) {
        Err(e) => error = Some(e),
        Ok(h) => {
            let name = wire::api_name(h.api).map_or(format!("Request kind {}", h.api), String::from);
            title = format!("{name}, version {}", h.version);
            if !wire::spoken(&h) {
                let known = wire::SPOKEN.iter().find(|s| s.0 == h.api);
                let what = known.map_or("this kind is not spoken here".into(), |s| {
                    format!("versions {} to {} are spoken here", s.2, s.3)
                });
                error = Some(WireError {
                    at: if known.is_some() { 2 } else { 0 },
                    what,
                });
            } else {
                match wire::body(&mut r, &h) {
                    Err(e) => error = Some(e),
                    Ok(Body::Produce { topics, .. }) => batches = topics.into_iter().flat_map(|t| t.1).filter_map(|p| p.1).collect(),
                    Ok(_) => {}
                }
            }
        }
    }
    fields.extend(r.into_trace().into_iter().map(|f| Field { at: f.at + shift, ..f }));
    for range in batches {
        let from = range.start;
        let mut r = Reader::traced(&raw[range]);
        let bad = match wire::batch(&mut r) {
            Ok(b) if b.attributes & 7 == 0 => wire::records(&mut r, b.count).err(),
            Ok(_) => None,
            Err(e) => Some(e),
        };
        fields.extend(r.into_trace().into_iter().map(|f| Field {
            at: f.at + from + shift,
            name: format!("batch.{}", f.name),
            ..f
        }));
        error = error.or(bad.map(|e| WireError { at: e.at + from, what: e.what }));
    }
    fields.sort_by_key(|f| f.at);
    if let Some(e) = &mut error {
        e.at += shift;
    }
    let (engine, answer) = ask(&raw).await;
    Told {
        title,
        bytes: raw.len() + shift,
        fields,
        error,
        engine,
        answer,
    }
}

/// Sends the bytes to an engine that was started for this one request.
async fn ask(raw: &[u8]) -> (String, String) {
    let none = |s: &str| (s.to_string(), String::new());
    let store = Store::new(Weather::CALM, 1);
    let Ok((_engines, ports)) = cluster(1, &store, Rules::ALL).await else {
        return none("No engine could be started.");
    };
    let answer = timeout(Duration::from_millis(1500), async {
        let mut s = TcpStream::connect(("127.0.0.1", ports[0])).await?;
        s.write_all(&(raw.len() as i32).to_be_bytes()).await?;
        s.write_all(raw).await?;
        read_frame(&mut s).await
    });
    let bytes = match answer.await {
        Err(_) => return none("The engine gave no answer within 1.5 seconds."),
        Ok(Err(_)) => return none("The engine closed the connection without an answer."),
        Ok(Ok(b)) => b,
    };
    let hex = bytes.iter().map(|b| format!("{b:02x}")).collect::<Vec<_>>().join(" ");
    let mut r = Reader::new(raw);
    let says = match wire::header(&mut r) {
        Ok(h) if h.api == wire::PRODUCE => match read_produce(&bytes) {
            Ok((code::NONE, base)) => format!("The engine stored the batch at offset {base}."),
            Ok((c, _)) => format!("The engine refused the batch: {}, error {c}.", code::name(c)),
            Err(_) => "The engine answered.".into(),
        },
        Ok(h) if h.api == wire::API_VERSIONS && !wire::spoken(&h) => {
            "The engine answered UNSUPPORTED_VERSION in the oldest format and listed the versions it speaks, so a newer client can try again.".into()
        }
        _ => format!("The engine answered with {} bytes.", bytes.len()),
    };
    (says, hex)
}

pub fn example(kind: &str) -> Option<String> {
    let values = [
        "{\"order\": 4711, \"total\": \"19.90\"}".to_string(),
        "{\"order\": 4712, \"total\": \"8.50\"}".to_string(),
    ];
    let mut batch = wire::write_batch(1000, 0, 0, &values);
    let raw = match kind {
        "produce" | "damaged" => {
            if kind == "damaged" {
                let at = batch.windows(5).position(|w| w == b"19.90")?;
                batch[at] = b'9';
            }
            let mut w = Writer::request(wire::PRODUCE, 7, 1);
            write_produce(&mut w, 0, &batch);
            w.frame()
        }
        "claim" => {
            let mut w = Writer::request(wire::FETCH, 4, 2);
            w.i32(-1)
                .i32(500)
                .i32(1)
                .i32(1 << 20)
                .i8(0)
                .i32(1)
                .str(TOPIC)
                .i32(2_000_000_000)
                .i32(0)
                .i64(0)
                .i32(1 << 20);
            w.frame()
        }
        "newer" => {
            let mut w = Writer::framed();
            w.i16(wire::API_VERSIONS)
                .i16(9)
                .i32(3)
                .str("newer-client")
                .varuint(0)
                .varuint(4)
                .raw(b"lib")
                .varuint(4)
                .raw(b"9.0")
                .varuint(0);
            w.frame()
        }
        _ => return None,
    };
    let hex: Vec<String> = raw.iter().map(|b| format!("{b:02x}")).collect();
    Some(hex.chunks(16).map(|c| c.join(" ")).collect::<Vec<_>>().join("\n"))
}
