//! One visitor's table: its own database, its live feed, and at most one rollout.
use crate::ch::{Ch, ChError, ChResult, Server};
use crate::feed::{insert_sql, repair_sql, rows_sql, seed_sql, Batch, Gate, SEED_ROWS};
use crate::model::{literal, parse, quote, Base, Column, Model};
use crate::plan::{build, Decisions, Facts, Misfit, Plan, Rollup, Sample};
use crate::rollout::Run;
use crate::sqlgen::{default_value, map, Diff, Names, Script};
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::{HashMap, VecDeque};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, Weak};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tokio::time::{sleep, timeout};

const BATCH_ROWS: u64 = 20;
const BATCH_EVERY: Duration = Duration::from_millis(400);
/// The feed rests when nobody is looking, and stops for good here.
const IDLE_SECS: u64 = 30;
const MAX_EVENTS: u64 = 500_000;
const MAX_WAITING: usize = 5_000;
const TOO_MANY_PARTITIONS: i32 = 252;

pub fn now() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs())
}

#[derive(Clone, Default, Serialize)]
pub struct Totals {
    pub in_table: u64,
    pub set_aside: u64,
    pub rollup: Option<u64>,
    pub stored: u64,
    pub missing: u64,
    pub doubled: u64,
}

/// The feed numbers its events in a field `id: UInt64`. While that field lasts, a lost row and a
/// doubled one can be told apart. Without it only the number of rows can be compared.
fn is_numbered(m: &Model) -> bool {
    m.column("id").is_some_and(|c| c.base == Base::UInt(64) && !c.nullable)
}

/// The rollout whose views copy each insert into a second table right now.
#[derive(Clone)]
pub struct Mirror {
    pub from: Model,
    pub to: Model,
    pub decisions: Decisions,
    pub version: u32,
}

pub struct Shared {
    pub source: String,
    pub model: Model,
    pub version: u32,
    pub rollup: Option<Rollup>,
    pub sent: u64,
    stored: u64,
    waiting: VecDeque<Batch>,
    batches: u64,
    numbered: bool,
    pub aside: Vec<String>,
    totals: Totals,
    feed_error: Option<String>,
    pub run: Option<Arc<Run>>,
    /// Changes only while writes are held.
    pub mirror: Option<Mirror>,
}

pub struct Workspace {
    pub db: String,
    pub ch: Ch,
    pub server: Arc<Server>,
    pub gate: Gate,
    pub shared: Mutex<Shared>,
    pub seen: AtomicU64,
    pub closed: AtomicBool,
}

impl Workspace {
    pub async fn open(server: Arc<Server>, db: String, source: &str, sample: bool) -> Result<Arc<Workspace>, String> {
        let model = parse(source).map_err(|e| format!("line {}: {}", e.line, e.message))?;
        if !server.ch.wait_up(Duration::from_secs(30)).await {
            return Err("the database has not started yet, try again in a moment".into());
        }
        let ch = server.ch.database(&db);
        let rollup = sample.then(|| Rollup { name: format!("{}ByDay", model.table), reads: vec!["at".into(), "event".into()] });
        let mut setup = vec![model.create_sql(&model.table), seed_sql(&model, now())];
        if let Some(r) = &rollup {
            let (table, name) = (quote(&model.table), quote(&r.name));
            let select = format!("SELECT toDate(at) AS day, event, count() AS events FROM {table} GROUP BY day, event");
            setup.push(format!("CREATE TABLE {name} (day Date, event LowCardinality(String), events Int64) ENGINE = SummingMergeTree ORDER BY (day, event)"));
            setup.push(format!("INSERT INTO {name} {select}"));
            setup.push(format!("CREATE MATERIALIZED VIEW {} TO {name} AS {select}", quote(&format!("{}__fill", r.name))));
        }
        let admin = &server.ch;
        let fill = || async {
            admin.run(&format!("DROP DATABASE IF EXISTS {} SYNC", quote(&db))).await?;
            admin.run(&format!("CREATE DATABASE {}", quote(&db))).await?;
            for sql in &setup {
                ch.run(sql).await?;
            }
            Ok(())
        };
        if let Err(e) = ch.patiently(fill).await {
            let _ = admin.run(&format!("DROP DATABASE IF EXISTS {} SYNC", quote(&db))).await;
            return Err(match e {
                ChError::Sql { code: TOO_MANY_PARTITIONS, .. } => {
                    "partitionBy would split the invented rows, five months of them, into more than 100 partitions, and ClickHouse refuses that in one insert. Pick a coarser one, such as toYYYYMM.".into()
                }
                e => e.to_string(),
            });
        }
        let shared = Shared {
            numbered: is_numbered(&model),
            source: source.into(),
            model,
            version: 1,
            rollup,
            sent: SEED_ROWS,
            stored: SEED_ROWS,
            waiting: VecDeque::new(),
            batches: 0,
            aside: vec![],
            totals: Totals::default(),
            feed_error: None,
            run: None,
            mirror: None,
        };
        let ws = Arc::new(Workspace {
            db,
            ch,
            server,
            gate: Gate::default(),
            shared: Mutex::new(shared),
            seen: AtomicU64::new(now()),
            closed: AtomicBool::new(false),
        });
        tokio::spawn(produce(Arc::downgrade(&ws)));
        tokio::spawn(write(Arc::downgrade(&ws)));
        Ok(ws)
    }

    pub async fn close(&self) {
        self.closed.store(true, Ordering::Relaxed);
        let run = self.shared.lock().unwrap().run.clone();
        if let Some(run) = run {
            run.stop();
        }
        self.gate.release();
        let _ = self.server.ch.run(&format!("DROP DATABASE IF EXISTS {} SYNC", quote(&self.db))).await;
    }

    pub fn run(&self) -> Option<Arc<Run>> {
        self.shared.lock().unwrap().run.clone()
    }

    pub fn busy(&self) -> bool {
        self.run().is_some_and(|r| r.is_running())
    }

    /// Counts everything while no batch is half written, so that the sum either adds up or is wrong.
    pub async fn refresh_totals(&self) -> ChResult<()> {
        let Ok(_guard) = timeout(Duration::from_millis(250), self.gate.enter()).await else { return Ok(()) };
        let (table, aside, rollup, stored, numbered) = {
            let s = self.shared.lock().unwrap();
            (s.model.table.clone(), s.aside.clone(), s.rollup.clone(), s.stored, s.numbered)
        };
        let in_table = self.ch.number(&format!("SELECT count() FROM {}", quote(&table))).await?;
        let mut set_aside = 0;
        for t in &aside {
            set_aside += self.ch.number(&format!("SELECT count() FROM {}", quote(t))).await?;
        }
        let rollup = match rollup {
            Some(r) => Some(self.ch.number(&format!("SELECT sum(events) FROM {}", quote(&r.name))).await?),
            None => None,
        };
        // Reading each id costs more than a count, and a rollout needs the machine for the copy.
        let kept = in_table + set_aside;
        let distinct = if numbered && !self.busy() {
            let all: Vec<_> = std::iter::once(&table).chain(&aside).map(|t| format!("SELECT id FROM {}", quote(t))).collect();
            self.ch.number(&format!("SELECT uniqExact(id) FROM ({})", all.join(" UNION ALL "))).await?
        } else {
            kept.min(stored)
        };
        let (missing, doubled) = (stored.saturating_sub(distinct), kept.saturating_sub(distinct));
        self.shared.lock().unwrap().totals = Totals { in_table, set_aside, rollup, stored, missing, doubled };
        Ok(())
    }

    pub fn totals(&self) -> Totals {
        self.shared.lock().unwrap().totals.clone()
    }

    pub async fn state(&self) -> Value {
        if self.ch.is_up() {
            let _ = self.refresh_totals().await;
        }
        let run = self.run().map(|r| r.view());
        let s = self.shared.lock().unwrap();
        json!({
            "database": { "up": self.ch.is_up(), "restarts": self.server.restarts.load(Ordering::Relaxed) },
            "table": s.model.table, "version": s.version, "source": s.source,
            "columns": s.model.columns.iter().map(|c| json!({"name": c.name, "type": c.sql_type()})).collect::<Vec<_>>(),
            "order_by": s.model.order_by,
            "sent": s.sent,
            "waiting": s.sent - s.stored,
            "totals": s.totals,
            "rollup": s.rollup,
            "writes_held": self.gate.is_held(),
            "feed_full": s.sent >= MAX_EVENTS,
            "feed_error": s.feed_error,
            "run": run,
        })
    }

    /// Reads the live table for what the rules need to know.
    async fn facts(&self, to: &Model, d: &Decisions) -> ChResult<Facts> {
        let (from, rollup) = {
            let s = self.shared.lock().unwrap();
            (s.model.clone(), s.rollup.clone())
        };
        for c in to.columns.iter().filter(|c| c.default.is_some()) {
            let no = || ChError::Invalid(format!("the default of {}, {}, is not a {}", c.name, c.fill_text(), c.base.sql()));
            let Some(value) = default_value(c) else { continue };
            match self.ch.number(&format!("SELECT ({value}) IS NULL")).await {
                Ok(0) => {}
                Ok(_) | Err(ChError::Sql { .. }) => return Err(no()),
                Err(down) => return Err(down),
            }
        }
        self.gather(&from, to, rollup, d).await
    }

    async fn gather(&self, from: &Model, to: &Model, rollup: Option<Rollup>, d: &Decisions) -> ChResult<Facts> {
        let live = quote(&from.table);
        let size = self
            .ch
            .rows(&format!(
                "SELECT partition_id, sum(rows), sum(bytes_on_disk) FROM system.parts WHERE active AND database = {} AND table = {} GROUP BY partition_id ORDER BY partition_id",
                literal(&self.db),
                literal(&from.table)
            ))
            .await?;
        let sum = |i: usize| size.iter().filter_map(|r| r[i].as_u64()).sum();
        let mut f = Facts {
            rows: sum(1),
            bytes: sum(2),
            free_bytes: self.ch.number("SELECT min(free_space) FROM system.disks").await?,
            months: size.iter().filter_map(|r| r[0].as_str().map(String::from)).collect(),
            rollup,
            ..Facts::default()
        };
        let diff = Diff::new(from, to, d);
        if diff.pairs().any(|(o, n)| !crate::sqlgen::convertible(o, n)) {
            return Ok(f);
        }
        for m in map(from, to, d) {
            let (Some(misfit), Some(old)) = (&m.misfit, &m.source) else { continue };
            let count = self.ch.number(&format!("SELECT count() FROM {live} AS s WHERE {misfit}")).await?;
            let shown = format!("ifNull(toString(s.{}), 'NULL')", quote(&old.name));
            let samples = self
                .ch
                .rows(&format!("SELECT substring({shown}, 1, 40) AS v, count() AS n FROM {live} AS s WHERE {misfit} GROUP BY v ORDER BY n DESC, v LIMIT 4"))
                .await?;
            let mut found = vec![];
            for r in &samples {
                let value = r[0].as_str().unwrap_or("").to_string();
                let one = format!("SELECT s.{} FROM {live} AS s WHERE {misfit} AND substring({shown}, 1, 40) = {} LIMIT 1", quote(&old.name), literal(&value));
                let cast = format!("SELECT toString(CAST(({one}), {}))", literal(&m.target.sql_type()));
                let plain = match self.ch.text(&cast).await {
                    Ok(v) => Some(v),
                    Err(ChError::Sql { .. }) => None,
                    Err(e) => return Err(e),
                };
                found.push(Sample { value, count: r[1].as_u64().unwrap_or(0), plain });
            }
            f.misfits.insert(m.target.name.clone(), Misfit { count, samples: found });
        }
        let filled = |c: &Column| {
            let q = quote(&c.name);
            if c.base.is_text() {
                format!("ifNull({q}, '') != ''")
            } else {
                format!("{q} IS NOT NULL")
            }
        };
        for c in diff.dropped.iter().chain(diff.renamed.iter().map(|(o, _)| o)) {
            let n = self.ch.number(&format!("SELECT count() FROM {live} WHERE {}", filled(c))).await?;
            f.filled.insert(c.name.clone(), n);
        }
        if let Some(sql) = Script::new(from, to, d, 0).partitions_after() {
            f.partitions_after = self.ch.number(&sql).await?;
        }
        Ok(f)
    }

    pub async fn plan(&self, to: &Model, d: &Decisions) -> Result<(Plan, Facts, u32), String> {
        // Another visitor may kill the shared server in the middle of our questions.
        let facts = self.ch.patiently(|| self.facts(to, d)).await.map_err(|e| match self.closed.load(Ordering::Relaxed) {
            true => "this table was replaced in the meantime, check the change again".into(),
            false => e.to_string(),
        })?;
        let s = self.shared.lock().unwrap();
        Ok((build(&s.model, to, &facts, d), facts, s.version))
    }

    /// The new model is live: from now on the feed writes its shape.
    pub fn went_live(&self, source: &str, model: &Model, version: u32, aside: Option<String>) {
        let mut s = self.shared.lock().unwrap();
        s.source = source.into();
        s.model = model.clone();
        s.numbered &= is_numbered(model);
        s.version = version;
        if let Some(a) = aside.filter(|a| !s.aside.contains(a)) {
            s.aside.push(a);
        }
    }

    pub async fn set_aside_rows(&self) -> ChResult<Value> {
        let Some(table) = self.shared.lock().unwrap().aside.last().cloned() else { return Ok(json!(null)) };
        let head = self
            .ch
            .rows(&format!("SELECT name FROM system.columns WHERE database = {} AND table = {} ORDER BY position", literal(&self.db), literal(&table)))
            .await?;
        let rows = self.ch.rows(&format!("SELECT * FROM {} ORDER BY tuple(*) DESC LIMIT 12", quote(&table))).await?;
        let columns: Vec<_> = head.into_iter().filter_map(|mut r| r.pop()).collect();
        Ok(json!({ "table": table, "columns": columns, "rows": rows }))
    }

    pub fn names(&self, version: u32) -> Names {
        Names::new(&self.shared.lock().unwrap().model.table, version)
    }

    /// Writes one batch as the live producer would, and returns when it is safely stored.
    async fn store(&self, batch: Batch) {
        let _guard = self.gate.enter().await;
        let model = self.shared.lock().unwrap().model.clone();
        let at = batch.at.to_string();
        let mut result = self.ch.run(&insert_sql(&model, batch.first, batch.rows, &at)).await.map(|_| ());
        let mut pause = 50;
        while let Err(e) = result {
            if self.closed.load(Ordering::Relaxed) {
                return;
            }
            self.shared.lock().unwrap().feed_error = Some(e.to_string());
            sleep(Duration::from_millis(pause)).await;
            pause = (pause * 2).min(1000);
            result = self.repair(&model, batch, &at).await;
        }
        let mut s = self.shared.lock().unwrap();
        s.waiting.pop_front();
        s.stored += batch.rows;
        s.feed_error = None;
    }

    /// Nobody knows how far a failed insert got: into the table, the rollup, the new
    /// table of a rollout, or none of them. Each is asked for itself.
    async fn repair(&self, model: &Model, batch: Batch, at: &str) -> ChResult<()> {
        self.ch.run(&repair_sql(model, batch.first, batch.rows, at)).await?;
        let (rollup, aside, mirror) = {
            let s = self.shared.lock().unwrap();
            (s.rollup.clone(), s.aside.clone(), s.mirror.clone())
        };
        if let Some(m) = mirror {
            let rows = rows_sql(model, batch.first, batch.rows, at);
            for sql in Script::new(&m.from, &m.to, &m.decisions, m.version).repair(&rows) {
                self.ch.run(&sql).await?;
            }
        }
        let Some(r) = rollup else { return Ok(()) };
        let day = format!("toDate(toDateTime({at}))");
        let mut parts = vec![format!("SELECT event, -events AS n FROM {} WHERE day = {day}", quote(&r.name))];
        for t in std::iter::once(&model.table).chain(&aside) {
            parts.push(format!("SELECT toLowCardinality(toString(event)) AS event, 1 AS n FROM {} WHERE toDate(at) = {day}", quote(t)));
        }
        let gap = format!("SELECT {day}, event, sum(n) AS gap FROM ({}) GROUP BY event HAVING gap != 0", parts.join(" UNION ALL "));
        self.ch.run(&format!("INSERT INTO {} {gap}", quote(&r.name))).await.map(|_| ())
    }
}

async fn produce(ws: Weak<Workspace>) {
    loop {
        sleep(BATCH_EVERY).await;
        let Some(ws) = ws.upgrade() else { return };
        if ws.closed.load(Ordering::Relaxed) {
            return;
        }
        let watched = now().saturating_sub(ws.seen.load(Ordering::Relaxed)) < IDLE_SECS || ws.busy();
        let mut s = ws.shared.lock().unwrap();
        if watched && s.sent < MAX_EVENTS && s.waiting.len() < MAX_WAITING {
            s.batches += 1;
            let batch = Batch { no: s.batches, first: s.sent + 1, rows: BATCH_ROWS, at: now() };
            s.sent += BATCH_ROWS;
            s.waiting.push_back(batch);
        }
    }
}

async fn write(ws: Weak<Workspace>) {
    loop {
        let Some(w) = ws.upgrade() else { return };
        if w.closed.load(Ordering::Relaxed) {
            return;
        }
        let next = w.shared.lock().unwrap().waiting.front().copied();
        match next {
            Some(batch) => w.store(batch).await,
            None => {
                drop(w);
                sleep(Duration::from_millis(50)).await;
            }
        }
    }
}

/// All visitors' tables on this machine. The oldest idle one makes room for a new visitor.
pub struct Workspaces {
    pub server: Arc<Server>,
    sample: String,
    limit: usize,
    opened: AtomicU64,
    open: tokio::sync::Mutex<HashMap<String, Arc<Workspace>>>,
}

impl Workspaces {
    pub fn new(server: Arc<Server>, sample: &str, limit: usize) -> Self {
        Workspaces { server, sample: sample.into(), limit, opened: AtomicU64::new(0), open: Default::default() }
    }

    /// A fresh name each time: a late insert for the old database can never land in the new one.
    fn database(&self, id: &str) -> String {
        format!("w_{id}_{}", self.opened.fetch_add(1, Ordering::Relaxed))
    }

    pub async fn get(&self, id: &str) -> Result<Arc<Workspace>, String> {
        let mut open = self.open.lock().await;
        if let Some(ws) = open.get(id) {
            ws.seen.store(now(), Ordering::Relaxed);
            return Ok(ws.clone());
        }
        if open.len() >= self.limit {
            let idle = |w: &Arc<Workspace>| now().saturating_sub(w.seen.load(Ordering::Relaxed)) > IDLE_SECS && !w.busy();
            let oldest = open.iter().filter(|(_, w)| idle(w)).min_by_key(|(_, w)| w.seen.load(Ordering::Relaxed)).map(|(k, _)| k.clone());
            let Some(ws) = oldest.and_then(|k| open.remove(&k)) else {
                return Err("all sample tables are in use by other visitors, try again in a minute".into());
            };
            ws.close().await;
        }
        let ws = Workspace::open(self.server.clone(), self.database(id), &self.sample, true).await?;
        open.insert(id.into(), ws.clone());
        Ok(ws)
    }

    pub async fn replace(&self, id: &str, source: Option<&str>) -> Result<Arc<Workspace>, String> {
        let source = source.unwrap_or(&self.sample);
        parse(source).map_err(|e| format!("line {}: {}", e.line, e.message))?;
        self.get(id).await?;
        let mut open = self.open.lock().await;
        // The new one first: if it cannot be made, the visitor keeps the table they have.
        let ws = Workspace::open(self.server.clone(), self.database(id), source, source == self.sample).await?;
        if let Some(old) = open.insert(id.into(), ws.clone()) {
            old.close().await;
        }
        Ok(ws)
    }
}
