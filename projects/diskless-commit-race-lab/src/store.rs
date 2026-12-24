//! A stand-in for object storage: slow, with a tail, and with answers that get lost.
//! It keeps what the commit rules lean on: `put_new` creates an object only if the name is free.

use std::collections::{BTreeMap, HashMap};
use std::ops::Range;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tokio::time::sleep;

#[derive(Clone, Copy, Debug)]
pub struct Weather {
    pub usual: Duration,
    /// One in so many puts takes `long` or `short` more, half of them each. 0 is never.
    pub stall_one_in: u64,
    pub short: Duration,
    pub long: Duration,
    /// One in so many conditional puts loses its answer after it was done.
    pub lose_one_in: u64,
}

impl Weather {
    pub const CALM: Weather = Weather {
        usual: Duration::ZERO,
        stall_one_in: 0,
        short: Duration::ZERO,
        long: Duration::ZERO,
        lose_one_in: 0,
    };
}

#[derive(Debug, PartialEq, Eq)]
pub enum PutNew {
    Created,
    Taken,
    NoAnswer,
}

#[derive(Default)]
pub struct Counts {
    pub puts: AtomicU64,
    pub gets: AtomicU64,
    pub deletes: AtomicU64,
    pub lost_answers: AtomicU64,
    pub stalls: AtomicU64,
}

type Object = (Arc<[u8]>, Instant);

pub struct Store {
    objects: Mutex<BTreeMap<String, Object>>,
    weather: Weather,
    dice: Dice,
    pub counts: Counts,
}

/// Small seeded generator (SplitMix64). Good enough to spread faults, not for secrets.
pub struct Dice(AtomicU64);

impl Dice {
    pub fn new(seed: u64) -> Dice {
        Dice(AtomicU64::new(seed))
    }
    pub fn roll(&self) -> u64 {
        let mut z = self.0.fetch_add(0x9e37_79b9_7f4a_7c15, Relaxed).wrapping_add(0x9e37_79b9_7f4a_7c15);
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^ (z >> 31)
    }
    pub fn one_in(&self, n: u64) -> bool {
        n > 0 && self.roll().is_multiple_of(n)
    }
}

impl Store {
    pub fn new(weather: Weather, seed: u64) -> Arc<Store> {
        Arc::new(Store {
            objects: Mutex::default(),
            weather,
            dice: Dice::new(seed),
            counts: Counts::default(),
        })
    }

    async fn travel(&self) {
        let usual = self.weather.usual.as_micros() as u64;
        if usual > 0 {
            sleep(Duration::from_micros(usual / 2 + self.dice.roll() % usual)).await;
        }
    }

    async fn stall(&self) {
        if self.dice.one_in(self.weather.stall_one_in) {
            self.counts.stalls.fetch_add(1, Relaxed);
            sleep(if self.dice.one_in(2) { self.weather.short } else { self.weather.long }).await;
        }
    }

    pub async fn put(&self, key: &str, bytes: Vec<u8>) {
        self.counts.puts.fetch_add(1, Relaxed);
        self.travel().await;
        self.objects.lock().unwrap().insert(key.into(), (bytes.into(), Instant::now()));
        self.stall().await;
    }

    pub async fn put_new(&self, key: &str, bytes: Vec<u8>) -> PutNew {
        self.counts.puts.fetch_add(1, Relaxed);
        self.stall().await;
        self.travel().await;
        {
            let mut all = self.objects.lock().unwrap();
            if all.contains_key(key) {
                return PutNew::Taken;
            }
            all.insert(key.into(), (bytes.into(), Instant::now()));
        }
        if self.dice.one_in(self.weather.lose_one_in) {
            self.counts.lost_answers.fetch_add(1, Relaxed);
            return PutNew::NoAnswer;
        }
        PutNew::Created
    }

    /// All objects `prefix` + number, from `from` on, without a gap. One read fetches the listing and the objects.
    pub async fn tail(&self, prefix: &str, from: u64) -> Vec<Arc<[u8]>> {
        self.counts.gets.fetch_add(1, Relaxed);
        self.travel().await;
        let all = self.objects.lock().unwrap();
        (from..).map_while(|n| all.get(&numbered(prefix, n)).map(|o| o.0.clone())).collect()
    }

    pub async fn get(&self, key: &str, range: Range<usize>) -> Option<Vec<u8>> {
        self.counts.gets.fetch_add(1, Relaxed);
        self.travel().await;
        self.objects.lock().unwrap().get(key)?.0.get(range).map(<[u8]>::to_vec)
    }

    pub async fn delete(&self, key: &str) {
        self.counts.deletes.fetch_add(1, Relaxed);
        self.travel().await;
        self.objects.lock().unwrap().remove(key);
    }

    /// Names under `prefix` that are older than `age`.
    pub async fn older(&self, prefix: &str, age: Duration) -> Vec<String> {
        self.counts.gets.fetch_add(1, Relaxed);
        self.travel().await;
        let all = self.objects.lock().unwrap();
        all.iter()
            .filter(|(k, o)| k.starts_with(prefix) && o.1.elapsed() >= age)
            .map(|(k, _)| k.clone())
            .collect()
    }

    pub fn sizes(&self) -> HashMap<&'static str, usize> {
        let all = self.objects.lock().unwrap();
        ["data/", "commit/"]
            .into_iter()
            .map(|p| (p, all.keys().filter(|k| k.starts_with(p)).count()))
            .collect()
    }
}

pub fn numbered(prefix: &str, n: u64) -> String {
    format!("{prefix}{n:020}")
}
