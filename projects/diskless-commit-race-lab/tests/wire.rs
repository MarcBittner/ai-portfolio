use racelab::commit::Rules;
use racelab::inspect::{example, explain, parse_hex};
use racelab::load::{Client, cluster, producer_id, read_all, read_produce, write_produce};
use racelab::store::{Dice, Store, Weather};
use racelab::wire::{self, Reader, code};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;

fn values(n: usize) -> Vec<String> {
    (0..n).map(|i| format!("v{i}")).collect()
}

#[test]
fn a_batch_reads_back_and_its_checksum_is_the_published_one() {
    assert_eq!(crc32c::crc32c(b"123456789"), 0xe306_9283);
    let mut raw = wire::write_batch(7, 0, 12, &values(3));
    wire::set_base(&mut raw, 500);
    let mut r = Reader::new(&raw);
    let h = wire::batch(&mut r).unwrap();
    assert_eq!((h.base, h.producer, h.seq, h.count), (500, 7, 12, 3));
    let v: Vec<_> = wire::records(&mut r, 3).unwrap().into_iter().map(|x| x.1.unwrap()).collect();
    assert_eq!(v, [b"v0", b"v1", b"v2"]);
}

#[test]
fn one_changed_byte_behind_the_checksum_is_found() {
    let raw = wire::write_batch(7, 0, 0, &values(2));
    for i in 17..raw.len() {
        let mut bad = raw.clone();
        bad[i] ^= 1;
        assert!(wire::batch(&mut Reader::new(&bad)).is_err(), "byte {i}");
    }
}

/// Damaged and cut requests must end in an error and not in a panic or a large allocation.
#[test]
fn a_hundred_thousand_damaged_requests_do_no_harm() {
    let dice = Dice::new(5);
    let kinds: Vec<Vec<u8>> = ["produce", "claim", "newer"]
        .iter()
        .map(|k| parse_hex(&example(k).unwrap()).unwrap()[4..].to_vec())
        .collect();
    let mut errors = 0;
    for n in 0..100_000 {
        let mut raw = kinds[n % kinds.len()].clone();
        for _ in 0..=dice.roll() % 4 {
            let at = dice.roll() as usize % raw.len();
            raw[at] = dice.roll() as u8;
        }
        if dice.one_in(3) {
            raw.truncate(dice.roll() as usize % raw.len());
        }
        let mut r = Reader::traced(&raw);
        let body = wire::header(&mut r).and_then(|h| if wire::spoken(&h) { wire::body(&mut r, &h).map(Some) } else { Ok(None) });
        errors += usize::from(body.is_err());
        // The records are read without the checksum in front, or hardly any damage would get this far.
        let from = raw.len().min(110);
        errors += usize::from(wire::records(&mut Reader::new(&raw[from..]), 2).is_err());
    }
    assert!(errors > 50_000, "{errors}");
}

#[tokio::test]
async fn examples_are_explained_and_answered_by_an_engine() {
    let ask = async |k: &str| explain(parse_hex(&example(k).unwrap()).unwrap()).await;
    let t = ask("produce").await;
    assert!(t.error.is_none() && t.engine.contains("stored the batch at offset 0"), "{t:?}");
    assert!(t.fields.iter().any(|f| f.name == "batch.records[1].value"));
    let t = ask("damaged").await;
    assert!(t.error.unwrap().what.starts_with("crc") && t.engine.contains("CORRUPT_MESSAGE"));
    let t = ask("claim").await;
    assert!(t.error.unwrap().what.contains("2000000000 items") && t.engine.contains("closed the connection"));
    assert!(ask("newer").await.engine.contains("UNSUPPORTED_VERSION"));
}

#[test]
fn pasted_text_is_checked() {
    assert_eq!(parse_hex("0x00 0A,\n\\xff").unwrap(), [0, 10, 255]);
    for bad in ["", "  ", "0", "xyz", "00 é"] {
        assert!(parse_hex(bad).is_err(), "{bad:?}");
    }
    assert!(parse_hex(&"00".repeat(70_000)).is_err());
}

async fn send(c: &mut Client, id: i64, seq: i32, n: usize) -> (i16, i64) {
    let batch = wire::write_batch(id, 0, seq, &values(n));
    read_produce(&c.ask(wire::PRODUCE, 7, |w| write_produce(w, 0, &batch)).await.unwrap()).unwrap()
}

#[tokio::test]
async fn a_producer_can_move_to_another_engine_in_the_middle() {
    let store = Store::new(Weather::CALM, 1);
    let (_engines, ports) = cluster(2, &store, Rules::ALL).await.unwrap();
    let id = producer_id(ports[0]).await.unwrap();
    assert_ne!(id, producer_id(ports[1]).await.unwrap());
    let (mut a, mut b) = (Client::open(ports[0]).await.unwrap(), Client::open(ports[1]).await.unwrap());
    assert_eq!(send(&mut a, id, 0, 3).await, (code::NONE, 0));
    assert_eq!(send(&mut b, id, 0, 3).await, (code::NONE, 0), "the same batch again");
    assert_eq!(send(&mut b, id, 3, 2).await, (code::NONE, 3));
    assert_eq!(send(&mut a, id, 9, 1).await.0, code::OUT_OF_ORDER_SEQUENCE_NUMBER);
    assert_eq!(send(&mut a, id, 5, 1).await, (code::NONE, 5));
    let offsets: Vec<i64> = read_all(ports[1], 0).await.unwrap().into_iter().map(|r| r.0).collect();
    assert_eq!(offsets, [0, 1, 2, 3, 4, 5]);
}

#[tokio::test]
async fn a_false_frame_size_closes_only_its_own_connection() {
    let store = Store::new(Weather::CALM, 1);
    let (_engines, ports) = cluster(1, &store, Rules::ALL).await.unwrap();
    for size in [-1i32, i32::MAX] {
        let mut s = TcpStream::connect(("127.0.0.1", ports[0])).await.unwrap();
        s.write_all(&size.to_be_bytes()).await.unwrap();
        let end = tokio::time::timeout(Duration::from_secs(2), s.read(&mut [0; 8]))
            .await
            .expect("the engine closes");
        assert!(matches!(end, Ok(0) | Err(_)));
    }
    assert!(producer_id(ports[0]).await.is_ok());
}
