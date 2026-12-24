//! The events that never stop while a table is being changed.
use crate::model::{literal, quote, Base, Column, Model};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Instant;
use tokio::sync::{watch, Mutex, MutexGuard};

/// Lets a rollout hold writes for a moment. The hold is a flag and not a lock guard on purpose:
/// if the worker dies between two statements of the swap, writes must keep waiting in the buffer
/// until the swap is settled, not run into a table that is half exchanged.
pub struct Gate {
    held: watch::Sender<bool>,
    batch: Mutex<()>,
    since: std::sync::Mutex<Option<Instant>>,
    longest_ms: AtomicU64,
}

impl Default for Gate {
    fn default() -> Self {
        Gate { held: watch::channel(false).0, batch: Mutex::new(()), since: Default::default(), longest_ms: AtomicU64::new(0) }
    }
}

impl Gate {
    /// The guard covers one batch with all its retries, so nobody sees a batch half settled.
    pub async fn enter(&self) -> MutexGuard<'_, ()> {
        let mut held = self.held.subscribe();
        loop {
            let _ = held.wait_for(|h| !*h).await;
            let guard = self.batch.lock().await;
            if !*self.held.borrow() {
                return guard;
            }
        }
    }

    pub async fn hold(&self) {
        if !self.held.send_replace(true) {
            *self.since.lock().unwrap() = Some(Instant::now());
        }
        drop(self.batch.lock().await);
    }

    pub fn release(&self) -> u64 {
        let ms = self.since.lock().unwrap().take().map_or(0, |t| t.elapsed().as_millis() as u64);
        self.longest_ms.fetch_max(ms, Ordering::Relaxed);
        self.held.send_replace(false);
        ms
    }

    pub fn is_held(&self) -> bool {
        *self.held.borrow()
    }

    pub fn longest_ms(&self) -> u64 {
        self.longest_ms.load(Ordering::Relaxed)
    }

    pub fn forget_longest(&self) {
        self.longest_ms.store(0, Ordering::Relaxed);
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Batch {
    pub no: u64,
    pub first: u64,
    pub rows: u64,
    pub at: u64,
}

/// An invented value for one column of event `number`, as SQL. The same number always gives the
/// same row, so a batch that is sent twice is the same batch.
fn value(c: &Column, at: &str) -> String {
    let hash = format!("cityHash64(number, {})", literal(&c.name));
    let name = c.name.to_lowercase();
    let pick = |list: &[&str]| {
        let l: Vec<_> = list.iter().map(|v| literal(v)).collect();
        format!("[{}][{hash} % {} + 1]", l.join(", "), list.len())
    };
    let v = match c.base {
        Base::DateTime => format!("toDateTime({at})"),
        Base::Bool => format!("{hash} % 2 = 1"),
        b if b.is_text() => match name.as_str() {
            n if n.contains("account") || n.contains("customer") || n.contains("tenant") => format!("concat('acct_', toString({hash} % 400))"),
            "event" | "kind" => pick(&["api_call", "export", "seat_login", "webhook"]),
            n if n.contains("region") => pick(&["eu-west", "us-east", "ap-south"]),
            "units" => format!("multiIf(number % 6007 = 0, '1,024', number % 97 = 0 AND number > {SEED_ROWS}, 'n/a', number % 5003 = 0, 'n/a', number % 20011 = 0, '', toString({hash} % 900 + 1))"),
            _ => format!("concat({}, toString({hash} % 1000))", literal(&format!("{}_", c.name))),
        },
        Base::UInt(64) if name == "id" => "number".into(),
        Base::UInt(n) | Base::Int(n) => format!("{hash} % {}", if n == 8 { 100 } else { 900 }),
        Base::Float(_) => format!("({hash} % 90000) / 100"),
        Base::Decimal(p, s) => format!("toDecimal64({hash} % {}, 0)", 10u64.pow((p - s).min(4) as u32)),
        _ => unreachable!("text is matched above"),
    };
    if c.nullable {
        format!("if({hash} % 11 = 0, NULL, {v})")
    } else {
        v
    }
}

pub const SEED_ROWS: u64 = 240_000;

pub fn insert_sql(m: &Model, first: u64, rows: u64, at: &str) -> String {
    let names: Vec<_> = m.columns.iter().map(|c| quote(&c.name)).collect();
    format!("INSERT INTO {} ({}) {}", quote(&m.table), names.join(", "), rows_sql(m, first, rows, at))
}

/// Stores the rows of a batch that are not in the table yet, told by their content.
/// ClickHouse's own insert tokens cannot do this: it notes the token before the rows, so a kill in
/// between makes the second try count as a repeat, and the batch is lost.
pub fn repair_sql(m: &Model, first: u64, rows: u64, at: &str) -> String {
    let (table, hash) = (quote(&m.table), m.row_hash());
    let names: Vec<_> = m.columns.iter().map(|c| quote(&c.name)).collect();
    format!("INSERT INTO {table} ({0}) SELECT {0} FROM ({1}) WHERE {hash} NOT IN (SELECT {hash} FROM {table})", names.join(", "), rows_sql(m, first, rows, at))
}

pub fn rows_sql(m: &Model, first: u64, rows: u64, at: &str) -> String {
    let values: Vec<_> = m.columns.iter().map(|c| format!("CAST({}, {}) AS {}", value(c, at), literal(&c.sql_type()), quote(&c.name))).collect();
    format!("SELECT {} FROM numbers({first}, {rows})", values.join(", "))
}

/// History: spread evenly over the five months before `now`.
pub fn seed_sql(m: &Model, now: u64) -> String {
    let span = 150 * 86_400;
    insert_sql(m, 1, SEED_ROWS, &format!("{} + intDiv(number * {span}, {SEED_ROWS})", now - span))
}
