//! The other end of `system::Processes`: one service or the thief, as a process of its own. The task
//! comes as one line of JSON on the input, never as an argument that others could see.
use crate::clock::Clock;
use crate::system::{command, give, Setup};
use crate::thief::{self, Task, Told};
use crate::watcher::Watcher;
use crate::{custodian, ledger, signer, watcher};
use serde::{Deserialize, Serialize};
use std::io::Write as _;
use std::path::Path;
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Child;

pub const FLAG: &str = "--run-part";

#[derive(Serialize, Deserialize)]
pub struct Service {
    port: u16,
    start_ms: u64,
    ms_per_hour: u64,
    config: serde_json::Value,
}

impl Service {
    pub fn from_setup(setup: &Setup, service: &str, clock: &Clock) -> Service {
        let config = match service {
            "ledger" => serde_json::to_value(&setup.ledger),
            "custodian" => serde_json::to_value(&setup.custodian),
            "signer" => serde_json::to_value(&setup.signer),
            _ => serde_json::to_value(&setup.watcher),
        };
        let (start_ms, ms_per_hour) = match clock {
            Clock::Live { start_ms, ms_per_hour } => (*start_ms, *ms_per_hour),
            Clock::Manual(_) => (0, 1000),
        };
        let port = setup.url(service).rsplit(':').next().and_then(|p| p.parse().ok()).unwrap_or(0);
        Service { port, start_ms, ms_per_hour, config: config.unwrap_or_default() }
    }
}

pub(crate) async fn spawn(program: &Path, service: &str, task: &Service) -> Result<Child, String> {
    let mut process = command(program, service).stdout(std::process::Stdio::null()).spawn().map_err(|e| format!("cannot start the {service}: {e}"))?;
    give(&mut process, &serde_json::to_string(task).map_err(|e| e.to_string())?).await?;
    Ok(process)
}

/// Starts the thief as a process and calls `each` for every step it reports.
pub async fn run_thief(program: &Path, task: &Task, mut each: impl FnMut(Told)) -> Result<(), String> {
    let mut process = command(program, "thief").stdout(std::process::Stdio::piped()).spawn().map_err(|e| format!("cannot start the thief: {e}"))?;
    give(&mut process, &serde_json::to_string(task).map_err(|e| e.to_string())?).await?;
    let output = process.stdout.take().ok_or("no output")?;
    let mut lines = BufReader::new(output).lines();
    while let Ok(Some(line)) = lines.next_line().await {
        if let Ok(told) = serde_json::from_str(&line) {
            each(told);
        }
    }
    let status = process.wait().await.map_err(|e| e.to_string())?;
    if status.success() { Ok(()) } else { Err("the thief stopped with an error".into()) }
}

/// Runs the part named after `FLAG`, if there is one. Returns None when this is a normal start.
pub fn run_if_asked() -> Option<Result<(), String>> {
    let mut args = std::env::args().skip(1);
    if args.next().as_deref() != Some(FLAG) {
        return None;
    }
    let part = args.next().unwrap_or_default();
    let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build();
    Some(match runtime {
        Ok(rt) => rt.block_on(run(&part)),
        Err(e) => Err(e.to_string()),
    })
}

async fn run(part: &str) -> Result<(), String> {
    let mut lines = BufReader::new(tokio::io::stdin()).lines();
    let task = lines.next_line().await.map_err(|e| e.to_string())?.ok_or("no task")?;
    let bad = |e: serde_json::Error| e.to_string();
    if part == "thief" {
        let task: Task = serde_json::from_str(&task).map_err(bad)?;
        return thief::run(task, |told| {
            let mut out = std::io::stdout();
            let text = serde_json::to_string(told).unwrap_or_default();
            writeln!(out, "{text}").and_then(|()| out.flush()).ok();
        })
        .await;
    }
    // When whoever started this part is gone, its input closes, and the part ends too.
    let parent_gone = async move { while let Ok(Some(_)) = lines.next_line().await {} };
    let task: Service = serde_json::from_str(&task).map_err(bad)?;
    let clock = Clock::Live { start_ms: task.start_ms, ms_per_hour: task.ms_per_hour };
    let router = match part {
        "ledger" => ledger::router(serde_json::from_value::<ledger::Config>(task.config).map_err(bad)?, clock),
        "custodian" => custodian::router(serde_json::from_value::<custodian::Config>(task.config).map_err(bad)?, clock)?,
        "signer" => signer::router(serde_json::from_value::<signer::Config>(task.config).map_err(bad)?, clock)?,
        "watcher" => {
            let watcher = Watcher::new(serde_json::from_value::<watcher::Config>(task.config).map_err(bad)?, clock);
            tokio::select! { () = watcher.run() => {}, () = parent_gone => {} }
            return Ok(());
        }
        _ => return Err(format!("no part named {part}")),
    };
    let listener = tokio::net::TcpListener::bind(("127.0.0.1", task.port)).await.map_err(|e| e.to_string())?;
    tokio::select! {
        r = async { axum::serve(listener, router).await } => r.map_err(|e| e.to_string()),
        () = parent_gone => Ok(()),
    }
}
