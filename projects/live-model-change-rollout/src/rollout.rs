//! Carries out a plan against the live table, and picks it up again after a crash.
//!
//! Everything the worker needs to continue is in the journal table and in ClickHouse's own system
//! tables. Nothing is taken from memory, because memory is what a crash takes away.
use crate::ch::{ChError, ChResult};
use crate::model::{literal, parse, quote, Model};
use crate::plan::{thousands, Decisions, Route};
use crate::sqlgen::{Names, Script};
use crate::workspace::{Mirror, Workspace};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::sync::atomic::Ordering;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tokio::task::AbortHandle;
use tokio::time::sleep;

const JOURNAL: &str = "rollout__journal";
const MAX_TRIES: usize = 40;
/// Rows per second, so that the live table keeps most of the machine.
const COPY_SPEED: &str = "60000";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Fault {
    None,
    KillDatabase,
    KillWorker,
    LoseRow,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Phase {
    Running,
    Interrupted,
    CheckFailed,
    Failed,
    Done,
    Abandoned,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Entry {
    pub seq: u64,
    pub step: String,
    pub state: String,
    pub note: String,
    pub data: Value,
    pub ms: u64,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Job {
    pub from: String,
    pub to: String,
    pub decisions: Decisions,
    /// The version the new model gets once it is live.
    pub version: u32,
    pub in_place: bool,
}

pub struct Run {
    pub id: String,
    pub fault: Fault,
    fired: Mutex<bool>,
    phase: Mutex<(Phase, String)>,
    entries: Mutex<Vec<Entry>>,
    began: Instant,
    task: Mutex<Option<AbortHandle>>,
}

enum Stop {
    /// The worker process is gone. Nothing was tidied up.
    Worker(String),
    Database(String),
    Check(String),
    /// The new table is in a state that cannot be told apart from a wrong one: make it again.
    Again(String),
    Broken(String),
}

impl From<ChError> for Stop {
    fn from(e: ChError) -> Stop {
        match e {
            ChError::Down(m) => Stop::Database(m),
            sql => Stop::Broken(sql.to_string()),
        }
    }
}

type Done<T = ()> = Result<T, Stop>;

impl Run {
    pub fn phase(&self) -> Phase {
        self.phase.lock().unwrap().0
    }
    pub fn is_running(&self) -> bool {
        self.phase() == Phase::Running
    }
    pub fn is_open(&self) -> bool {
        !matches!(self.phase(), Phase::Done | Phase::Abandoned)
    }
    pub fn entries(&self) -> Vec<Entry> {
        self.entries.lock().unwrap().clone()
    }
    pub fn stop(&self) {
        if let Some(t) = self.task.lock().unwrap().take() {
            t.abort();
        }
    }
    fn set(&self, phase: Phase, why: impl Into<String>) {
        *self.phase.lock().unwrap() = (phase, why.into());
    }
    fn fire(&self, fault: Fault) -> bool {
        self.fault == fault && !std::mem::replace(&mut *self.fired.lock().unwrap(), true)
    }
    fn has_fired(&self) -> bool {
        *self.fired.lock().unwrap()
    }
    pub fn view(&self) -> Value {
        let (phase, reason) = self.phase.lock().unwrap().clone();
        json!({ "id": self.id, "phase": phase, "reason": reason, "fault": self.fault, "journal": self.entries() })
    }
}

/// Checks the plan once more against the live table, then hands it to a worker.
pub async fn start(ws: &Arc<Workspace>, source: &str, decisions: Decisions, fault: Fault) -> Result<Arc<Run>, String> {
    let to = parse(source).map_err(|e| format!("line {}: {}", e.line, e.message))?;
    let (plan, _, version) = ws.plan(&to, &decisions).await?;
    if plan.status != crate::plan::Status::Ready || plan.route == Route::Nothing {
        return Err(plan.headline);
    }
    let run = {
        let mut s = ws.shared.lock().unwrap();
        if s.run.as_ref().is_some_and(|r| r.is_open()) {
            return Err("another rollout of this table is not finished: resume or abandon it first".into());
        }
        if s.version != version {
            return Err("the live model changed while this plan was made: check the change again".into());
        }
        let run = Arc::new(Run {
            id: format!("{}-v{}-{}", ws.db, version + 1, s.sent),
            fault,
            fired: Mutex::new(false),
            phase: Mutex::new((Phase::Running, String::new())),
            entries: Mutex::new(vec![]),
            began: Instant::now(),
            task: Mutex::new(None),
        });
        s.run = Some(run.clone());
        run
    };
    ws.gate.forget_longest();
    let job =
        Job { from: ws.shared.lock().unwrap().source.clone(), to: source.into(), decisions, version: version + 1, in_place: plan.route == Route::InPlace };
    let begin = || async {
        ws.ch
            .run(&format!("CREATE TABLE IF NOT EXISTS {JOURNAL} (run String, seq UInt64, step String, state String, note String, data String, ms UInt64) ENGINE = MergeTree ORDER BY (run, seq)"))
            .await?;
        write(ws, &run, "job", "start", "", serde_json::to_value(&job).unwrap_or_default()).await
    };
    if let Err(e) = ws.ch.patiently(begin).await {
        ws.shared.lock().unwrap().run = None;
        return Err(e.to_string());
    }
    launch(ws, &run);
    Ok(run)
}

pub async fn resume(ws: &Arc<Workspace>) -> Result<(), String> {
    let run = ws.run().ok_or("there is no rollout to resume")?;
    if !ws.ch.wait_up(Duration::from_secs(20)).await {
        return Err("the database is still restarting, try again in a moment".into());
    }
    {
        let mut phase = run.phase.lock().unwrap();
        match phase.0 {
            Phase::Interrupted | Phase::CheckFailed | Phase::Failed => {}
            _ => return Err("this rollout is not waiting to be resumed".into()),
        }
        let again = phase.0 != Phase::Interrupted;
        *phase = (Phase::Running, String::new());
        drop(phase);
        if again {
            // A copy that failed its check is not repaired but made again from the live table.
            begin_again(&run, "");
        }
    }
    launch(ws, &run);
    Ok(())
}

/// Seen by the next `drive`, which writes it to the journal.
fn begin_again(run: &Run, why: &str) {
    let entry = Entry { seq: u64::MAX, step: "restart".into(), state: "start".into(), note: why.into(), data: Value::Null, ms: 0 };
    run.entries.lock().unwrap().push(entry);
}

pub async fn abandon(ws: &Arc<Workspace>) -> Result<(), String> {
    let run = ws.run().ok_or("there is no rollout to abandon")?;
    if !run.is_open() || run.is_running() {
        return Err("only a rollout that has stopped can be abandoned".into());
    }
    let clear = async {
        let job = load(ws, &run).await?;
        let n = ws.names(job.version);
        if is_swapped(ws, &run, &n).await? {
            return Err(Stop::Broken("the new table is already live: roll out the old model to go back".into()));
        }
        end_queries(ws, &run).await?;
        ws.gate.hold().await;
        let gone = match drop_views(ws, &n).await {
            Ok(()) => drop_tables(ws, &n, true).await,
            failed => failed,
        };
        ws.gate.release();
        gone?;
        write(ws, &run, "abandon", "done", "The new table and its views are gone. The live table was never touched.", Value::Null).await?;
        Ok(())
    };
    match clear.await {
        Ok(()) => {
            run.set(Phase::Abandoned, "");
            Ok(())
        }
        Err(Stop::Worker(m) | Stop::Database(m) | Stop::Check(m) | Stop::Again(m) | Stop::Broken(m)) => Err(m),
    }
}

fn launch(ws: &Arc<Workspace>, run: &Arc<Run>) {
    let task = tokio::spawn(look_after(ws.clone(), run.clone())).abort_handle();
    *run.task.lock().unwrap() = Some(task);
}

async fn look_after(ws: Arc<Workspace>, run: Arc<Run>) {
    for _ in 0..MAX_TRIES {
        let stop = match drive(&ws, &run).await {
            Ok(()) => return run.set(Phase::Done, ""),
            Err(stop) => stop,
        };
        match stop {
            Stop::Worker(why) => return run.set(Phase::Interrupted, why),
            // A kill can cut an insert between the live table and the new one. That explains the
            // difference, so the copy is made again. Without a kill somebody has to look.
            // A row that the reader asked to lose is not explained by a kill, whoever sent that.
            Stop::Check(why) if crashed_since(&run, &ws) && !(run.fault == Fault::LoseRow && run.has_fired()) => {
                begin_again(&run, &format!("{why} The database died during this copy."))
            }
            Stop::Check(why) => return run.set(Phase::CheckFailed, why),
            Stop::Broken(why) => {
                retreat(&ws, &run).await;
                return run.set(Phase::Failed, why);
            }
            Stop::Again(why) => begin_again(&run, &why),
            Stop::Database(why) => {
                // Asked for by the reader: wait, so that the state after the crash can be seen.
                // Never while writes are held, they must not wait for a person.
                if run.has_fired() && !ws.gate.is_held() && run.phase() == Phase::Running && run.fault == Fault::KillDatabase && !already_resumed(&run) {
                    return run.set(
                        Phase::Interrupted,
                        format!("ClickHouse was killed in the middle of a copy ({why}). It restarts by itself, and the live table keeps every row."),
                    );
                }
                ws.ch.wait_up(Duration::from_secs(60)).await;
                sleep(Duration::from_millis(200)).await;
            }
        }
    }
    retreat(&ws, &run).await;
    run.set(Phase::Failed, "the database went away too many times");
}

fn crashed_since(run: &Run, ws: &Workspace) -> bool {
    let start = last(run, "prepare").and_then(|e| e.data["restarts"].as_u64());
    start.is_some_and(|n| n != u64::from(ws.server.restarts.load(Ordering::Relaxed)))
}

fn already_resumed(run: &Run) -> bool {
    run.entries().iter().any(|e| e.step == "resume")
}

/// After an error of ClickHouse itself: take the views off the live table and let writes go on.
async fn retreat(ws: &Arc<Workspace>, run: &Arc<Run>) {
    if let Ok(job) = load(ws, run).await {
        let n = ws.names(job.version);
        ws.gate.hold().await;
        if matches!(is_swapped(ws, run, &n).await, Ok(false)) {
            let _ = drop_views(ws, &n).await;
        }
    }
    ws.gate.release();
}

async fn write(ws: &Workspace, run: &Run, step: &str, state: &str, note: &str, data: Value) -> ChResult<()> {
    let seq = run.entries.lock().unwrap().iter().filter(|e| e.seq != u64::MAX).map(|e| e.seq).max().unwrap_or(0) + 1;
    let ms = run.began.elapsed().as_millis() as u64;
    let text = data.to_string();
    let values = [&run.id, step, state, note, &text].map(literal);
    let sql = format!("INSERT INTO {JOURNAL} VALUES ({}, {seq}, {}, {}, {}, {}, {ms})", values[0], values[1], values[2], values[3], values[4]);
    ws.ch.run(&sql).await?;
    run.entries.lock().unwrap().push(Entry { seq, step: step.into(), state: state.into(), note: note.into(), data, ms });
    Ok(())
}

async fn load(ws: &Workspace, run: &Run) -> Done<Job> {
    let rows = ws.ch.rows(&format!("SELECT seq, step, state, note, data, ms FROM {JOURNAL} WHERE run = {} ORDER BY seq", literal(&run.id))).await?;
    let text = |v: &Value| v.as_str().unwrap_or("").to_string();
    let entries: Vec<Entry> = rows
        .iter()
        .map(|r| Entry {
            seq: r[0].as_u64().unwrap_or(0),
            step: text(&r[1]),
            state: text(&r[2]),
            note: text(&r[3]),
            data: serde_json::from_str(r[4].as_str().unwrap_or("null")).unwrap_or(Value::Null),
            ms: r[5].as_u64().unwrap_or(0),
        })
        .collect();
    let job = entries.first().and_then(|e| serde_json::from_value(e.data.clone()).ok());
    *run.entries.lock().unwrap() = entries;
    job.ok_or(Stop::Broken("the journal has no job for this rollout".into()))
}

/// The last entry of a step since the rollout was last started from the beginning.
fn last(run: &Run, step: &str) -> Option<Entry> {
    let entries = run.entries.lock().unwrap();
    entries.iter().rev().take_while(|e| e.step != "restart").find(|e| e.step == step).cloned()
}

fn is_done(run: &Run, step: &str) -> bool {
    last(run, step).is_some_and(|e| e.state == "done")
}

async fn drive(ws: &Arc<Workspace>, run: &Arc<Run>) -> Done {
    let again = run.entries().last().filter(|e| e.step == "restart" && e.seq == u64::MAX).map(|e| e.note.clone());
    let picked_up = run.entries().len() > 1;
    let job = load(ws, run).await?;
    let broken = |m: crate::model::ModelError| Stop::Broken(m.message);
    let (from, to) = (parse(&job.from).map_err(broken)?, parse(&job.to).map_err(broken)?);
    let w = Worker { ws, run, job: &job, s: Script::new(&from, &to, &job.decisions, job.version), to: &to };
    if let Some(why) = again {
        let logged = w.log("restart", "start", format!("{why} Starting again from the live table.").trim(), Value::Null).await;
        if logged.is_err() {
            begin_again(run, &why);
        }
        logged?;
    } else if picked_up {
        let n = run.entries().iter().filter(|e| e.state == "done").count();
        w.log("resume", "done", &format!("Read the journal: {n} finished entries are kept."), Value::Null).await?;
    }
    end_queries(ws, run).await?;
    if job.in_place {
        w.in_place().await
    } else {
        w.rebuild().await
    }
}

/// A worker that died leaves its last INSERT running inside ClickHouse. It would go on writing
/// into the staging table while the next worker empties it.
async fn end_queries(ws: &Workspace, run: &Run) -> ChResult<()> {
    ws.ch.run(&format!("KILL QUERY WHERE startsWith(query_id, {}) SYNC", literal(&run.id))).await.map(|_| ())
}

async fn uuid(ws: &Workspace, table: &str) -> ChResult<String> {
    ws.ch.text(&format!("SELECT toString(uuid) FROM system.tables WHERE database = {} AND name = {}", literal(&ws.db), literal(table))).await
}

/// EXCHANGE may have happened just before a crash. The table's own id tells, the journal cannot.
async fn is_swapped(ws: &Workspace, run: &Run, n: &Names) -> ChResult<bool> {
    let Some(e) = last(run, "swap") else { return Ok(false) };
    Ok(e.data["next"].as_str().is_some_and(|id| !id.is_empty()) && e.data["next"] == json!(uuid(ws, &n.live).await?))
}

/// Only while writes are held.
async fn drop_views(ws: &Workspace, n: &Names) -> ChResult<()> {
    ws.shared.lock().unwrap().mirror = None;
    for v in [&n.to_next, &n.to_aside] {
        ws.ch.run(&format!("DROP VIEW IF EXISTS {} SYNC", quote(v))).await?;
    }
    Ok(())
}

async fn drop_table(ws: &Workspace, name: &str) -> ChResult<()> {
    ws.ch.run(&format!("DROP TABLE IF EXISTS {} SYNC", quote(name))).await.map(|_| ())
}

async fn drop_tables(ws: &Workspace, n: &Names, keep_before: bool) -> ChResult<()> {
    for t in [&n.next, &n.stage, &n.snap, &n.aside, &n.aside_stage, &n.check_old, &n.check_new] {
        drop_table(ws, t).await?;
    }
    if !keep_before {
        drop_table(ws, &n.before).await?;
    }
    Ok(())
}

async fn partitions(ws: &Workspace, table: &str) -> ChResult<Vec<(String, u64)>> {
    let sql = format!(
        "SELECT partition_id, sum(rows) FROM system.parts WHERE active AND database = {} AND table = {} GROUP BY partition_id ORDER BY partition_id",
        literal(&ws.db),
        literal(table)
    );
    let rows = ws.ch.rows(&sql).await?;
    Ok(rows.iter().map(|r| (r[0].as_str().unwrap_or("").to_string(), r[1].as_u64().unwrap_or(0))).collect())
}

/// A copy made of hard links: it takes milliseconds and no disk, however large the table is.
async fn freeze(ws: &Workspace, table: &str, copy: &str) -> ChResult<()> {
    drop_table(ws, copy).await?;
    ws.ch.run(&format!("CREATE TABLE {} AS {}", quote(copy), quote(table))).await?;
    for (id, _) in partitions(ws, table).await? {
        ws.ch.run(&format!("ALTER TABLE {} ATTACH PARTITION ID {} FROM {}", quote(copy), literal(&id), quote(table))).await?;
    }
    Ok(())
}

async fn count(ws: &Workspace, table: &str) -> ChResult<u64> {
    ws.ch.number(&format!("SELECT count() FROM {}", quote(table))).await
}

/// One staged partition on its way into the new table. The order is fixed in the journal.
#[derive(Serialize, Deserialize)]
struct Move {
    from: String,
    to: String,
    part: String,
    rows: u64,
}

struct Worker<'a> {
    ws: &'a Arc<Workspace>,
    run: &'a Arc<Run>,
    job: &'a Job,
    s: Script<'a>,
    to: &'a Model,
}

impl Worker<'_> {
    async fn log(&self, step: &str, state: &str, note: &str, data: Value) -> Done {
        Ok(write(self.ws, self.run, step, state, note, data).await?)
    }

    async fn sql(&self, sql: &str) -> Done<String> {
        Ok(self.ws.ch.run(sql).await?)
    }

    fn n(&self) -> &Names {
        &self.s.names
    }

    async fn rebuild(&self) -> Done {
        if !is_done(self.run, "prepare") {
            self.prepare().await?;
        }
        if !is_done(self.run, "cut") {
            self.cut().await?;
        }
        let months = partitions(self.ws, &self.n().snap).await?;
        if !is_done(self.run, "check") && !is_done(self.run, "swap") {
            for (i, (id, rows)) in months.iter().enumerate() {
                self.copy(id, *rows, i == months.len().min(3) - 1).await?;
            }
            self.check().await?;
        }
        if !is_done(self.run, "swap") {
            self.swap().await?;
        }
        self.clean().await
    }

    async fn prepare(&self) -> Done {
        let restarts = self.ws.server.restarts.load(Ordering::Relaxed);
        self.log("prepare", "start", "", Value::Null).await?;
        self.ws.gate.hold().await;
        drop_views(self.ws, self.n()).await?;
        self.ws.gate.release();
        drop_tables(self.ws, self.n(), false).await?;
        self.sql(&self.s.create_next()).await?;
        if self.s.sets_aside() {
            self.sql(&self.s.create_aside(&self.n().aside)).await?;
        }
        let lookup = self.lookup(&self.n().live).await?;
        self.log("prepare", "done", "", json!({ "lookup": lookup, "restarts": restarts })).await
    }

    /// Rows ClickHouse reads to find one value of the first field in the new sort order.
    async fn lookup(&self, table: &str) -> Done<Value> {
        let first = &self.to.order_by[0];
        if self.s.from.order_by.first() == Some(first) || self.s.from.column(first).is_none() {
            return Ok(Value::Null);
        }
        let value = match last(self.run, "prepare").and_then(|e| e.data["lookup"]["value"].as_str().map(String::from)) {
            Some(v) => v,
            None => self.ws.ch.text(&format!("SELECT toString({}) FROM {} LIMIT 1", quote(first), quote(table))).await?,
        };
        let ty = self.to.column(first).map(|c| c.sql_type()).unwrap_or_default();
        let sql = format!("SELECT count() FROM {} WHERE {} = CAST({}, {})", quote(table), quote(first), literal(&value), literal(&ty));
        let read = self.ws.ch.ask(&sql, &[]).await?.read_rows;
        Ok(json!({ "column": first, "value": value, "read": read, "of": count(self.ws, table).await? }))
    }

    /// The one moment that decides which rows are old and which are new. Both sides are fixed while
    /// writes are held, so no row can be copied twice or missed.
    async fn cut(&self) -> Done {
        let n = self.n();
        self.log("cut", "start", "", Value::Null).await?;
        self.ws.gate.hold().await;
        drop_views(self.ws, n).await?;
        self.sql(&format!("TRUNCATE TABLE {} SYNC", quote(&n.next))).await?;
        if self.s.sets_aside() {
            self.sql(&format!("TRUNCATE TABLE {} SYNC", quote(&n.aside))).await?;
            self.sql(&self.s.view_aside()).await?;
        }
        self.sql(&self.s.view_next()).await?;
        freeze(self.ws, &n.live, &n.snap).await?;
        let months = partitions(self.ws, &n.snap).await?;
        let rows: u64 = months.iter().map(|m| m.1).sum();
        let note = format!("{} rows are before the line.", thousands(rows));
        self.log("cut", "done", &note, json!({ "partitions": months, "rows": rows })).await?;
        let mirror = Mirror { from: self.s.from.clone(), to: self.to.clone(), decisions: self.job.decisions.clone(), version: self.job.version };
        self.ws.shared.lock().unwrap().mirror = Some(mirror);
        let ms = self.ws.gate.release();
        self.log("cut:held", "done", &format!("Writes were held for {ms} ms."), json!({ "ms": ms })).await
    }

    async fn copy(&self, id: &str, rows: u64, fault_here: bool) -> Done {
        let n = self.n();
        let step = format!("copy:{id}");
        let before = last(self.run, &step);
        let state = before.as_ref().map_or("", |e| e.state.as_str());
        if state == "done" {
            return Ok(());
        }
        if state != "staged" {
            let mut note = String::new();
            if state == "start" {
                let partial = count(self.ws, &n.stage).await.unwrap_or(0);
                note = format!(
                    "The last try died with {} rows in staging, and the partition has {}. Staging is emptied and the partition is copied again.",
                    thousands(partial),
                    thousands(rows)
                );
            }
            self.log(&step, "start", &note, json!({ "rows": rows })).await?;
            drop_table(self.ws, &n.stage).await?;
            self.sql(&self.s.create_stage()).await?;
            self.fill(&step, &self.s.copy_month(id), fault_here).await?;
            // One part per partition: a move of a single part is less likely to be cut in two.
            self.sql(&self.s.merge_stage()).await?;
            let copied = count(self.ws, &n.stage).await?;
            let mut aside = 0;
            if self.s.sets_aside() {
                drop_table(self.ws, &n.aside_stage).await?;
                self.sql(&self.s.create_aside(&n.aside_stage)).await?;
                self.sql(&self.s.copy_aside(id)).await?;
                aside = count(self.ws, &n.aside_stage).await?;
            }
            if copied + aside != rows {
                return Err(Stop::Broken(format!("partition {id} has {rows} rows, the copy has {copied} and {aside} set aside")));
            }
            let mut moves: Vec<Move> = vec![];
            for (from, to) in [(&n.stage, &n.next), (&n.aside_stage, &n.aside)] {
                moves.extend(partitions(self.ws, from).await?.into_iter().map(|(part, rows)| Move { from: from.clone(), to: to.clone(), part, rows }));
            }
            self.log(&step, "staged", "", json!({ "rows": rows, "copied": copied, "aside": aside, "moves": moves })).await?;
        }
        let staged = last(self.run, &step).map(|e| e.data).unwrap_or(Value::Null);
        let moves: Vec<Move> = serde_json::from_value(staged["moves"].clone()).unwrap_or_default();
        let done = if state == "staged" { self.already_moved(&moves).await? } else { 0 };
        for m in &moves[done..] {
            self.sql(&format!("ALTER TABLE {} MOVE PARTITION ID {} TO TABLE {}", quote(&m.from), literal(&m.part), quote(&m.to))).await?;
        }
        let note = if state == "staged" { format!("{done} of {} moves had gone through before the crash.", moves.len()) } else { String::new() };
        self.log(&step, "done", &note, staged).await
    }

    /// After a kill, ClickHouse can bring back staging rows that it had already moved, so the staging
    /// table cannot say what is done. The row counts can: everything in the new tables is either from
    /// a finished partition, or came in since the line was drawn, or was moved just before the crash.
    async fn already_moved(&self, moves: &[Move]) -> Done<usize> {
        let (ws, n) = (self.ws, self.n());
        ws.gate.hold().await;
        let new = count(ws, &n.next).await? + if self.s.sets_aside() { count(ws, &n.aside).await? } else { 0 };
        let live = count(ws, &n.live).await?;
        ws.gate.release();
        let finished: u64 = partitions(ws, &n.snap).await?.iter().filter(|(id, _)| is_done(self.run, &format!("copy:{id}"))).map(|p| p.1).sum();
        let before_line = count(ws, &n.snap).await?;
        let mut left = (new + before_line) as i64 - (finished + live) as i64;
        let mut done = 0;
        while left > 0 && done < moves.len() {
            left -= moves[done].rows as i64;
            done += 1;
        }
        if left != 0 {
            return Err(Stop::Again("The crash cut a move in two.".into()));
        }
        Ok(done)
    }

    async fn fill(&self, step: &str, sql: &str, fault_here: bool) -> Done {
        let query = format!("{}-{}-{}", self.run.id, step.replace(':', "-"), self.run.entries().len());
        let settings = [
            ("query_id", query.as_str()),
            ("max_execution_speed", COPY_SPEED),
            ("timeout_before_checking_execution_speed", "0"),
            ("max_block_size", "4096"),
            ("min_insert_block_size_rows", "8192"),
        ];
        let insert = self.ws.ch.ask(sql, &settings);
        let database = fault_here && self.run.fire(Fault::KillDatabase);
        if !database && !(fault_here && self.run.fire(Fault::KillWorker)) {
            insert.await?;
            return Ok(());
        }
        let half_way = async {
            while count(self.ws, &self.n().stage).await.unwrap_or(0) == 0 {
                sleep(Duration::from_millis(5)).await;
            }
        };
        tokio::select! {
            done = insert => { done?; }
            _ = half_way => {}
        }
        if database {
            self.ws.server.kill().await;
            return Err(Stop::Database("SIGKILL".into()));
        }
        // Returning here drops the connection and leaves the INSERT running, as a dead worker does.
        Err(Stop::Worker("The rollout worker died in the middle of a copy. Its last INSERT was left running in ClickHouse.".into()))
    }

    async fn check(&self) -> Done {
        let n = self.n();
        if self.run.fire(Fault::LoseRow) {
            self.ws.ch.ask(&self.s.lose_row(), &[("mutations_sync", "1")]).await?;
        }
        self.log("check", "start", "", Value::Null).await?;
        self.ws.gate.hold().await;
        freeze(self.ws, &n.live, &n.check_old).await?;
        freeze(self.ws, &n.next, &n.check_new).await?;
        let aside = if self.s.sets_aside() { count(self.ws, &n.aside).await? } else { 0 };
        self.ws.gate.release();
        let expected = self.ws.ch.rows(&self.s.expected(&n.check_old, None)).await?;
        let actual = self.ws.ch.rows(&self.s.actual(&n.check_new)).await?;
        let old_rows = count(self.ws, &n.check_old).await?;
        let sum = |rows: &[Vec<Value>]| -> u64 { rows.iter().filter_map(|r| r[1].as_u64()).sum() };
        let trouble = differences(&expected, &actual).or_else(|| {
            let fit = sum(&expected);
            (fit + aside != old_rows).then(|| format!("{} rows did not fit, but {} were set aside", old_rows - fit, aside))
        });
        drop_table(self.ws, &n.check_old).await?;
        drop_table(self.ws, &n.check_new).await?;
        if let Some(what) = trouble {
            self.log("check", "failed", &what, Value::Null).await?;
            return Err(Stop::Check(format!("{what}. Nothing was swapped: the live table is as it was.")));
        }
        let note = format!("{} rows agree in every column, {} are set aside.", thousands(sum(&actual)), thousands(aside));
        self.log("check", "done", &note, json!({ "rows": sum(&actual), "aside": aside })).await
    }

    async fn swap(&self) -> Done {
        let (ws, n) = (self.ws, self.n());
        ws.gate.hold().await;
        if !is_swapped(ws, self.run, n).await? {
            let next = uuid(ws, &n.next).await?;
            self.log("swap", "start", "", json!({ "next": next })).await?;
            let old = count(ws, &n.live).await?;
            let new = count(ws, &n.next).await?;
            let aside = if self.s.sets_aside() { count(ws, &n.aside).await? } else { 0 };
            if old != new + aside {
                ws.gate.release();
                let what = format!("the live table has {old} rows, the new one {new} and {aside} set aside");
                self.log("check", "failed", &what, Value::Null).await?;
                return Err(Stop::Check(format!("{what}. Nothing was swapped.")));
            }
            drop_views(ws, n).await?;
            self.sql(&format!("EXCHANGE TABLES {} AND {}", quote(&n.live), quote(&n.next))).await?;
        }
        if !uuid(ws, &n.next).await?.is_empty() {
            drop_table(ws, &n.before).await?;
            self.sql(&format!("RENAME TABLE {} TO {}", quote(&n.next), quote(&n.before))).await?;
        }
        self.log("swap", "done", "The new model is live.", Value::Null).await?;
        self.went_live();
        let ms = ws.gate.release();
        self.log("swap:held", "done", &format!("Writes were held for {ms} ms."), json!({ "ms": ms })).await
    }

    fn went_live(&self) {
        let aside = self.s.sets_aside().then(|| self.n().aside.clone());
        self.ws.went_live(&self.job.to, self.to, self.job.version, aside);
    }

    async fn clean(&self) -> Done {
        // A crash after the last journal entry of the swap leaves these two undone.
        self.went_live();
        self.ws.gate.release();
        self.log("clean", "start", "", Value::Null).await?;
        for t in [&self.n().snap, &self.n().stage, &self.n().aside_stage] {
            drop_table(self.ws, t).await?;
        }
        let lookup = self.lookup(&self.n().live).await?;
        self.log("clean", "done", "", json!({ "lookup": lookup, "longest_hold_ms": self.ws.gate.longest_ms() })).await
    }

    async fn in_place(&self) -> Done {
        let (ws, n) = (self.ws, self.n());
        if !is_done(self.run, "alter") {
            self.log("alter", "start", "", Value::Null).await?;
            ws.gate.hold().await;
            if !self.is_altered().await? {
                freeze(ws, &n.live, &n.before).await?;
                self.sql(&self.s.alter(&self.job.decisions)).await?;
            }
            self.log("alter", "done", "The new model is live.", Value::Null).await?;
            self.went_live();
            let ms = ws.gate.release();
            self.log("alter:held", "done", &format!("Writes were held for {ms} ms."), json!({ "ms": ms })).await?;
        }
        self.went_live();
        ws.gate.release();
        self.log("settle", "start", "", Value::Null).await?;
        loop {
            let sql = format!(
                "SELECT command, latest_fail_reason FROM system.mutations WHERE database = {} AND table = {} AND NOT is_done",
                literal(&ws.db),
                literal(&n.live)
            );
            let open = ws.ch.rows(&sql).await?;
            if let Some(why) = open.iter().filter_map(|r| r[1].as_str()).find(|w| !w.is_empty()) {
                return Err(Stop::Broken(format!("the background rewrite fails: {why}")));
            }
            if open.is_empty() {
                break;
            }
            sleep(Duration::from_millis(100)).await;
        }
        self.log("settle", "done", "", json!({ "longest_hold_ms": ws.gate.longest_ms() })).await
    }

    /// One ALTER is all or nothing, so comparing the columns is enough to know if it went through.
    /// A change of defaults only does not show in names and types, but doing it twice is harmless.
    async fn is_altered(&self) -> Done<bool> {
        let shape = |m: &Model| m.columns.iter().map(|c| (c.name.clone(), c.sql_type())).collect::<Vec<_>>();
        if shape(self.s.from) == shape(self.to) {
            return Ok(false);
        }
        let sql = format!(
            "SELECT name, type, default_expression FROM system.columns WHERE database = {} AND table = {}",
            literal(&self.ws.db),
            literal(&self.n().live)
        );
        let rows = self.ws.ch.rows(&sql).await?;
        let has = |c: &crate::model::Column| {
            rows.iter().any(|r| r[0] == json!(c.name) && r[1] == json!(c.sql_type()) && r[2].as_str().is_some_and(|d| d.is_empty()) == c.default.is_none())
        };
        Ok(rows.len() == self.to.columns.len() && self.to.columns.iter().all(has))
    }
}

/// Names the first partition that differs, in rows or in content.
fn differences(expected: &[Vec<Value>], actual: &[Vec<Value>]) -> Option<String> {
    let find = |rows: &[Vec<Value>], p: &Value| rows.iter().find(|r| r[0] == *p).cloned();
    let all = expected.iter().chain(actual).map(|r| r[0].clone());
    for p in all {
        let name = match p.as_str() {
            Some("all rows") | None => "The table".to_string(),
            Some(id) => format!("Partition {id}"),
        };
        let (e, a) = (find(expected, &p), find(actual, &p));
        let rows = |r: &Option<Vec<Value>>| r.as_ref().and_then(|r| r[1].as_u64()).unwrap_or(0);
        if rows(&e) != rows(&a) {
            return Some(format!("{name} should have {} rows, the copy has {}", thousands(rows(&e)), thousands(rows(&a))));
        }
        if e != a {
            return Some(format!("{name} has the right number of rows, but some values differ"));
        }
    }
    None
}
