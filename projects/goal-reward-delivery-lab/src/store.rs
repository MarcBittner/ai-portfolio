//! One SQLite database per run: wallet ledger, idempotency keys and the outbox.

use std::sync::{Arc, Mutex};

use rusqlite::{params, Connection, OptionalExtension};

#[derive(Clone)]
pub struct Store(Arc<Mutex<Connection>>);

#[derive(Clone, Debug)]
pub struct Delivery {
    pub id: i64,
    pub lane: &'static str,
    pub fan_id: String,
}

const SCHEMA: &str = "
CREATE TABLE ledger (entry INTEGER PRIMARY KEY, account TEXT NOT NULL, coins INTEGER NOT NULL);
CREATE TABLE idempotency (key TEXT PRIMARY KEY);
CREATE TABLE events (provider_event_id TEXT PRIMARY KEY);
CREATE TABLE outbox (id INTEGER PRIMARY KEY, event TEXT NOT NULL, lane TEXT NOT NULL,
                     fan_id TEXT NOT NULL, delivered INTEGER NOT NULL DEFAULT 0);
";

pub const REWARD_POOL: &str = "reward-pool";

impl Store {
    pub fn new() -> rusqlite::Result<Self> {
        let db = Connection::open_in_memory()?;
        db.execute_batch(SCHEMA)?;
        Ok(Self(Arc::new(Mutex::new(db))))
    }

    fn db(&self) -> std::sync::MutexGuard<'_, Connection> {
        self.0.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    /// Both ledger legs and the idempotency key commit together or not at all.
    pub fn credit(&self, fan_id: &str, coins: i64, key: &str) -> rusqlite::Result<(i64, bool)> {
        let mut db = self.db();
        let tx = db.transaction()?;
        let replayed = !key.is_empty()
            && tx.execute("INSERT OR IGNORE INTO idempotency (key) VALUES (?1)", [key])? == 0;
        if !replayed {
            for (account, amount) in [(fan_id, coins), (REWARD_POOL, -coins)] {
                tx.execute(
                    "INSERT INTO ledger (account, coins) VALUES (?1, ?2)",
                    params![account, amount],
                )?;
            }
        }
        let balance = tx.query_row(
            "SELECT COALESCE(SUM(coins), 0) FROM ledger WHERE account = ?1",
            [fan_id],
            |row| row.get(0),
        )?;
        tx.commit()?;
        Ok((balance, replayed))
    }

    /// Transactional outbox: the event and every delivery it owes are one commit.
    /// Returns false when the score provider has already sent this event.
    pub fn accept_event(&self, event: &str, owed: &[(&str, String)]) -> rusqlite::Result<bool> {
        let mut db = self.db();
        let tx = db.transaction()?;
        let fresh = tx.execute(
            "INSERT OR IGNORE INTO events (provider_event_id) VALUES (?1)",
            [event],
        )? == 1;
        if fresh {
            for (lane, fan_id) in owed {
                tx.execute(
                    "INSERT INTO outbox (event, lane, fan_id) VALUES (?1, ?2, ?3)",
                    params![event, lane, fan_id],
                )?;
            }
        }
        tx.commit()?;
        Ok(fresh)
    }

    pub fn pending(&self, lane: &'static str) -> rusqlite::Result<Vec<Delivery>> {
        let db = self.db();
        let mut query = db.prepare(
            "SELECT id, fan_id FROM outbox WHERE lane = ?1 AND delivered = 0 ORDER BY id",
        )?;
        let rows = query.query_map([lane], |row| {
            Ok(Delivery {
                id: row.get(0)?,
                lane,
                fan_id: row.get(1)?,
            })
        })?;
        rows.collect()
    }

    pub fn mark_delivered(&self, id: i64) -> rusqlite::Result<()> {
        self.db()
            .execute("UPDATE outbox SET delivered = 1 WHERE id = ?1", [id])?;
        Ok(())
    }

    pub fn balance(&self, account: &str) -> rusqlite::Result<i64> {
        self.db()
            .query_row(
                "SELECT SUM(coins) FROM ledger WHERE account = ?1",
                [account],
                |row| row.get::<_, Option<i64>>(0),
            )
            .optional()
            .map(|found| found.flatten().unwrap_or(0))
    }

    pub fn ledger_sum(&self) -> rusqlite::Result<i64> {
        self.db()
            .query_row("SELECT COALESCE(SUM(coins), 0) FROM ledger", [], |row| {
                row.get(0)
            })
    }
}
