//! One live system for each visitor, at most four at a time, each for five minutes.
use lossmap_core::hashlog::{self, Line, Witness};
use lossmap_core::model::Loss;
use lossmap_core::report::{Design, Outcome};
use lossmap_lab::child::run_thief;
use lossmap_lab::ledger::Entry;
use lossmap_lab::system::{measure, timed, Measured, Processes};
use lossmap_lab::thief::{Task, Told, ACCOUNT};
use lossmap_lab::watcher::read;
use lossmap_lab::wire::{new_id, Book};
use serde::Serialize;
use std::collections::HashMap;
use std::io::{Seek as _, SeekFrom, Write as _};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex as Quick, PoisonError};
use std::time::{Duration, Instant};
use tokio::sync::Mutex;

pub const AT_ONCE: usize = 4;
/// One hour of the sample system takes one second.
pub const MS_PER_HOUR: u64 = 1000;

#[derive(Clone)]
pub struct Systems {
    program: PathBuf,
    lifetime: Duration,
    all: Arc<Quick<HashMap<String, Arc<Live>>>>,
}

pub struct Live {
    ends: Instant,
    pub processes: Mutex<Option<Processes>>,
    run: Quick<Run>,
}

/// What the thief was sent to do and what came of it.
#[derive(Clone, Serialize)]
pub struct Run {
    pub design: String,
    pub stolen: Vec<String>,
    /// The design in which the search found the attack that is run.
    pub found_in: String,
    pub computed: Loss,
    pub outcome: Option<Outcome>,
    pub told: Vec<Told>,
    pub finished: bool,
    pub problem: Option<String>,
}

#[derive(Serialize)]
pub struct View {
    seconds_left: u64,
    minute: u64,
    run: Run,
    tokens: Option<u64>,
    bonds: Option<u64>,
    without_a_bond: Option<u64>,
    price: Option<u16>,
    paused: Option<String>,
    pause_reason: Option<String>,
    minting: String,
    measured: Option<Measured>,
    /// From the first bad token to the first pause.
    pause_after: Option<PauseAfter>,
    custodian_answers: bool,
    watcher_runs: bool,
    journal: Vec<Entry>,
    log_lines: usize,
    log: Vec<Line>,
}

#[derive(Serialize)]
struct PauseAfter {
    minutes: u64,
    ms: u64,
}

pub enum Problem {
    Busy(u64),
    Gone,
    Other(String),
}

fn quick<T>(m: &Quick<T>) -> std::sync::MutexGuard<'_, T> {
    m.lock().unwrap_or_else(PoisonError::into_inner)
}

impl Systems {
    pub fn new(program: PathBuf, seconds: u64) -> Systems {
        let systems = Systems { program, lifetime: Duration::from_secs(seconds), all: Arc::default() };
        let sweep = systems.clone();
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(Duration::from_millis(500)).await;
                let old: Vec<String> = quick(&sweep.all).iter().filter(|(_, l)| l.ends <= Instant::now()).map(|(id, _)| id.clone()).collect();
                for id in old {
                    sweep.end(&id).await;
                }
            }
        });
        systems
    }

    pub fn get(&self, id: &str) -> Result<Arc<Live>, Problem> {
        quick(&self.all).get(id).cloned().ok_or(Problem::Gone)
    }

    pub async fn end(&self, id: &str) {
        let live = quick(&self.all).get(id).cloned();
        if let Some(live) = live {
            if let Some(mut p) = live.processes.lock().await.take() {
                for service in lossmap_lab::system::SERVICES {
                    p.kill(service).await;
                }
            }
            // The place is free only when the processes are gone.
            quick(&self.all).remove(id);
        }
    }

    pub async fn end_all(&self) {
        let ids: Vec<String> = quick(&self.all).keys().cloned().collect();
        for id in ids {
            self.end(&id).await;
        }
    }

    pub async fn start(&self, design: Arc<Design>, run: Run, replaces: Option<&str>) -> Result<String, Problem> {
        if let Some(old) = replaces {
            self.end(old).await;
        }
        let id = new_id();
        let live = Arc::new(Live { ends: Instant::now() + self.lifetime, processes: Mutex::new(None), run: Quick::new(run.clone()) });
        {
            let mut all = quick(&self.all);
            if all.len() >= AT_ONCE {
                let free = all.values().map(|l| l.ends.saturating_duration_since(Instant::now()).as_secs() + 1).min();
                return Err(Problem::Busy(free.unwrap_or(1)));
            }
            all.insert(id.clone(), live.clone());
        }
        let processes = match Processes::start(&self.program, &design, MS_PER_HOUR).await {
            Ok(p) => p,
            Err(e) => {
                quick(&self.all).remove(&id);
                return Err(Problem::Other(e));
            }
        };
        if let Some(outcome) = &run.outcome {
            let task = Task { ledger: processes.setup.url("ledger"), files: processes.setup.files(&design, &run.stolen), steps: timed(outcome) };
            let (program, live) = (self.program.clone(), live.clone());
            tokio::spawn(async move {
                let result = run_thief(&program, &task, |told| quick(&live.run).told.push(told)).await;
                let mut run = quick(&live.run);
                run.finished = true;
                run.problem = result.err();
            });
        } else {
            quick(&live.run).finished = true;
        }
        *live.processes.lock().await = Some(processes);
        Ok(id)
    }
}

fn log_path(p: &Processes) -> PathBuf {
    p.setup.folder.join("signer").join("log.jsonl")
}

/// Changes one word of an old line on the disk, behind the back of the signer. The new word has the same
/// length, so a line written at the same moment is not disturbed.
fn change_a_line(path: &Path) -> Result<(u64, String, String), String> {
    let text = std::fs::read_to_string(path).map_err(|_| "the log is still empty".to_string())?;
    let (old, new) = ("\"what\":\"compared\"", "\"what\":\"approved\"");
    let mut start = 0;
    for (i, line) in text.split_inclusive('\n').enumerate() {
        if let (true, Some(at)) = (i >= 1, line.find(old)) {
            let mut file = std::fs::OpenOptions::new().write(true).open(path).map_err(|e| e.to_string())?;
            file.seek(SeekFrom::Start((start + at) as u64)).and_then(|_| file.write_all(new.as_bytes())).map_err(|e| e.to_string())?;
            return Ok((i as u64 + 1, "compared".into(), "approved".into()));
        }
        start += line.len();
    }
    Err("no old line to change yet. Wait a second".into())
}

/// Somebody changes a line of a copy and then writes every later hash again.
fn rewrite(text: &str) -> String {
    let mut before = hashlog::FIRST.to_string();
    let mut out = String::new();
    for (i, line) in text.lines().filter_map(|l| serde_json::from_str::<Line>(l).ok()).enumerate() {
        let mut line = line;
        if i == 1 {
            line.what = "approved".into();
        }
        line.rehash(&before);
        before.clone_from(&line.hash);
        out += &(serde_json::to_string(&line).unwrap_or_default() + "\n");
    }
    out
}

impl Live {
    pub async fn view(&self) -> Result<View, Problem> {
        let guard = self.processes.lock().await;
        let p = guard.as_ref().ok_or(Problem::Gone)?;
        let book: Option<Book> = p.book().await.ok();
        let statement: Option<serde_json::Value> = read(&p.http, &format!("{}/statement", p.setup.url("custodian"))).await.ok();
        let bonds = statement
            .and_then(|s| s.get("body")?.as_str().and_then(|b| serde_json::from_str::<serde_json::Value>(b).ok()))
            .and_then(|b| b.get("bonds")?.as_u64());
        let journal: Vec<Entry> = read(&p.http, &format!("{}/journal", p.setup.url("ledger"))).await.unwrap_or_default();
        let bad = journal.iter().find(|e| (e.what == "window" || e.what == "mint") && e.text.contains(ACCOUNT));
        let pause_after = bad.and_then(|b| {
            let pause = journal.iter().find(|e| e.what == "paused" && e.ms >= b.ms)?;
            Some(PauseAfter { minutes: pause.minute.saturating_sub(b.minute), ms: pause.ms - b.ms })
        });
        let log = std::fs::read_to_string(log_path(p)).unwrap_or_default();
        let lines: Vec<Line> = log.lines().filter_map(|l| serde_json::from_str(l).ok()).collect();
        let within = p.setup.ledger.compared_within_minutes;
        let minting = match &book {
            None => "The ledger does not answer.".to_string(),
            Some(b) if b.paused.is_some() => format!("Stopped: paused by {}. {}.", b.paused.clone().unwrap_or_default(), b.pause_reason.trim_end_matches('.')),
            Some(b) if within.is_some_and(|w| b.minute.saturating_sub(b.last_compared) > w) => {
                format!("Stopped: the last comparison is {} minutes old. The ledger wants one in the last {}.", b.minute - b.last_compared, within.unwrap_or(0))
            }
            Some(_) => "Open: the last comparison matched.".to_string(),
        };
        Ok(View {
            seconds_left: self.ends.saturating_duration_since(Instant::now()).as_secs(),
            minute: p.clock.minute(),
            run: quick(&self.run).clone(),
            tokens: book.as_ref().map(|b| b.tokens),
            bonds,
            without_a_bond: book.as_ref().zip(bonds).map(|(b, bonds)| b.tokens.saturating_sub(bonds)),
            price: book.as_ref().map(|b| b.price),
            paused: book.as_ref().and_then(|b| b.paused.clone()),
            pause_reason: book.as_ref().map(|b| b.pause_reason.clone()),
            minting,
            measured: book.as_ref().map(measure),
            pause_after,
            custodian_answers: p.is_running("custodian"),
            watcher_runs: p.is_running("watcher"),
            journal,
            log_lines: lines.len(),
            log: lines.into_iter().take(6).collect(),
        })
    }

    pub async fn act(&self, action: &str) -> Result<serde_json::Value, Problem> {
        let mut guard = self.processes.lock().await;
        let p = guard.as_mut().ok_or(Problem::Gone)?;
        let say = |ok: bool, text: String| Ok(serde_json::json!({ "ok": ok, "text": text }));
        let hashes = format!("{}/hashes", p.setup.url("custodian"));
        match action {
            "silence-custodian" => {
                p.kill("custodian").await;
                say(true, "The custodian process was ended. No statement comes any more.".into())
            }
            "start-custodian" => {
                p.start_service("custodian").await.map_err(Problem::Other)?;
                say(true, "The custodian runs again with its saved books.".into())
            }
            "kill-watcher" => {
                p.kill("watcher").await;
                say(true, "The watcher process was ended. Nobody compares any more.".into())
            }
            "start-watcher" => {
                p.start_service("watcher").await.map_err(Problem::Other)?;
                say(true, "The watcher runs again.".into())
            }
            "mint" => match p.mint_with_a_bond(1000).await {
                Ok(text) => say(true, format!("The ledger answers: {text}")),
                Err(text) => say(false, format!("The ledger answers: {text}")),
            },
            "change-log-line" => {
                let (n, old, new) = change_a_line(&log_path(p)).map_err(Problem::Other)?;
                say(true, format!("Line {n} on the disk: \"{old}\" became \"{new}\"."))
            }
            "check-log" => {
                let witnesses: Vec<Witness> = read(&p.http, &hashes).await.unwrap_or_default();
                let log = std::fs::read_to_string(log_path(p)).unwrap_or_default();
                match hashlog::check(&log, &witnesses) {
                    Ok(n) => say(true, format!("{n} lines, each with the hash of the line before. {} copies of the last hash at the custodian agree.", witnesses.len())),
                    Err(e) => say(false, format!("Found: {e}.")),
                }
            }
            "rewrite-log" => {
                let witnesses: Vec<Witness> = read(&p.http, &hashes).await.map_err(|_| Problem::Other("the custodian is silent, and it has the copies".into()))?;
                let log = rewrite(&std::fs::read_to_string(log_path(p)).unwrap_or_default());
                let alone = if hashlog::check(&log, &[]).is_ok() { "finds nothing" } else { "finds a fault" };
                match hashlog::check(&log, &witnesses) {
                    Ok(_) => say(true, format!("On a rewritten copy the log alone {alone}. The custodian has no copy of a later hash yet, so this would go unnoticed.")),
                    Err(e) => say(false, format!("On a rewritten copy the log alone {alone}. With the custodian's copies: {e}.")),
                }
            }
            _ => Err(Problem::Other("no such button".into())),
        }
    }
}
