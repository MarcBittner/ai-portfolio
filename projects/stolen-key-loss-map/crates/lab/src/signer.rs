//! Stand-in for a cloud key service: holds the key files, decides who may ask, writes every decision to
//! a log. A thief with a copy of a key file does not appear in this log.
use crate::clock::Clock;
use crate::wire::{read_key, sign, Order, Refusal};
use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use ed25519_dalek::SigningKey;
use lossmap_core::hashlog::{Line, Witness};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::io::Write as _;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

/// The last hash goes to the custodian after this many lines.
const COPY_EVERY: u64 = 8;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    /// Folder with one `<name>.key` for each key, and `log.jsonl`.
    pub folder: PathBuf,
    pub keys: Vec<String>,
    pub custodian: String,
    /// Login to its password.
    pub logins: BTreeMap<String, String>,
    /// Key to the logins that may sign with it.
    pub may_ask: BTreeMap<String, Vec<String>>,
}

struct Signer {
    config: Config,
    clock: Clock,
    keys: BTreeMap<String, SigningKey>,
    http: reqwest::Client,
    last: Mutex<Option<Line>>,
    /// The last line whose hash the custodian has.
    copied: AtomicU64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Ask {
    pub login: String,
    pub password: String,
    pub key: String,
    pub body: String,
}

type Shared = Arc<Signer>;

impl Signer {
    fn write(&self, ask: &Ask, decision: &str) -> Result<Line, String> {
        // The first word of the order is enough for the log; the login and key are not trusted for length.
        let what = serde_json::from_str::<Order>(&ask.body).map_or("unreadable".to_string(), |o| {
            serde_json::to_value(o).ok().and_then(|v| v.get("do").and_then(|d| d.as_str()).map(str::to_string)).unwrap_or_default()
        });
        let short = |s: &str| s.chars().take(60).collect::<String>();
        let minute = self.clock.minute();
        let at = format!("{}:{:02}", minute / 60, minute % 60);
        let mut last = self.last.lock().unwrap_or_else(PoisonError::into_inner);
        let line = Line::after(last.as_ref(), at, short(&ask.login), short(&ask.key), what, decision.into());
        let text = serde_json::to_string(&line).map_err(|e| e.to_string())? + "\n";
        std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(self.config.folder.join("log.jsonl"))
            .and_then(|mut f| f.write_all(text.as_bytes()))
            .map_err(|e| format!("the log cannot be written, so nothing is signed: {e}"))?;
        *last = Some(line.clone());
        Ok(line)
    }

    /// If the custodian does not answer, the next line tries again.
    fn copy_hash(self: &Arc<Self>, line: &Line) {
        let copied = self.copied.load(Ordering::Relaxed);
        if copied > 0 && line.n < copied + COPY_EVERY {
            return;
        }
        let (signer, copy) = (self.clone(), Witness { n: line.n, hash: line.hash.clone() });
        tokio::spawn(async move {
            let sent = signer.http.post(format!("{}/hashes", signer.config.custodian)).json(&copy).send().await;
            if sent.is_ok_and(|r| r.status().is_success()) {
                signer.copied.fetch_max(copy.n, Ordering::Relaxed);
            }
        });
    }
}

async fn ask(State(s): State<Shared>, Json(ask): Json<Ask>) -> Response {
    let known = s.config.logins.get(&ask.login).is_some_and(|p| *p == ask.password);
    let allowed = known && s.config.may_ask.get(&ask.key).is_some_and(|l| l.contains(&ask.login));
    let decision = if allowed { "signed" } else if known { "refused: may not use this key" } else { "refused: unknown login" };
    let line = match s.write(&ask, decision) {
        Ok(line) => line,
        Err(error) => return (StatusCode::CONFLICT, Json(Refusal { error })).into_response(),
    };
    s.copy_hash(&line);
    match s.keys.get(&ask.key) {
        Some(key) if allowed => Json(serde_json::json!({ "signature": sign(key, &ask.body) })).into_response(),
        _ => (StatusCode::FORBIDDEN, Json(Refusal { error: decision.into() })).into_response(),
    }
}

async fn log(State(s): State<Shared>) -> Response {
    match std::fs::read_to_string(s.config.folder.join("log.jsonl")) {
        Ok(text) => text.into_response(),
        Err(_) => String::new().into_response(),
    }
}

pub fn router(config: Config, clock: Clock) -> Result<Router, String> {
    let mut keys = BTreeMap::new();
    for name in &config.keys {
        keys.insert(name.clone(), read_key(&config.folder.join(format!("{name}.key")))?);
    }
    let signer = Signer { config, clock, keys, http: reqwest::Client::new(), last: Mutex::new(None), copied: AtomicU64::new(0) };
    Ok(Router::new().route("/sign", post(ask)).route("/log", get(log)).with_state(Arc::new(signer)))
}
