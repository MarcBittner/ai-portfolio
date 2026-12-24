//! Holds the bonds and signs a statement of them. It also keeps copies of the signer's last log hash,
//! because the signer cannot change them here.
use crate::clock::Clock;
use crate::wire::{read_key, sign, Cash, Refusal, Statement};
use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use ed25519_dalek::SigningKey;
use lossmap_core::hashlog::Witness;
use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use std::sync::{Arc, Mutex, PoisonError};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    /// Folder with `custodian.key` and `books.json`, which survives a restart.
    pub folder: PathBuf,
    pub ledger: String,
    pub bonds_at_start: u64,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
struct Books {
    deposits: u64,
    hashes: Vec<Witness>,
}

struct Custodian {
    config: Config,
    clock: Clock,
    key: SigningKey,
    http: reqwest::Client,
    books: Mutex<Books>,
}

impl Custodian {
    fn change(&self, f: impl FnOnce(&mut Books)) -> Result<(), String> {
        let mut books = self.books.lock().unwrap_or_else(PoisonError::into_inner);
        f(&mut books);
        let text = serde_json::to_string(&*books).map_err(|e| e.to_string())?;
        std::fs::write(self.config.folder.join("books.json"), text).map_err(|e| e.to_string())
    }
}

type Shared = Arc<Custodian>;

async fn statement(State(c): State<Shared>) -> Response {
    let cash = match c.http.get(format!("{}/cash", c.config.ledger)).send().await {
        Ok(r) => r.json::<Cash>().await,
        Err(e) => Err(e),
    };
    let Ok(cash) = cash else {
        return (StatusCode::FAILED_DEPENDENCY, Json(Refusal { error: "the ledger does not answer".into() })).into_response();
    };
    let deposits = c.books.lock().unwrap_or_else(PoisonError::into_inner).deposits;
    let bonds = (c.config.bonds_at_start + deposits + cash.into_bonds).saturating_sub(cash.out_of_bonds);
    let statement = Statement { minute: c.clock.minute(), bonds, price: 10_000 };
    let body = serde_json::to_string(&statement).unwrap_or_default();
    let signature = sign(&c.key, &body);
    Json(serde_json::json!({ "body": body, "signature": signature })).into_response()
}

#[derive(Deserialize)]
struct Deposit {
    bonds: u64,
}

fn saved(result: Result<(), String>) -> Response {
    match result {
        Ok(()) => StatusCode::NO_CONTENT.into_response(),
        Err(error) => (StatusCode::CONFLICT, Json(Refusal { error })).into_response(),
    }
}

pub fn router(config: Config, clock: Clock) -> Result<Router, String> {
    let key = read_key(&config.folder.join("custodian.key"))?;
    let books = std::fs::read_to_string(config.folder.join("books.json")).ok().and_then(|t| serde_json::from_str(&t).ok()).unwrap_or_default();
    let custodian = Custodian { config, clock, key, http: reqwest::Client::new(), books: Mutex::new(books) };
    Ok(Router::new()
        .route("/statement", get(statement))
        .route("/deposit", post(|State(c): State<Shared>, Json(d): Json<Deposit>| async move { saved(c.change(|b| b.deposits = b.deposits.saturating_add(d.bonds))) }))
        .route("/hashes", post(|State(c): State<Shared>, Json(w): Json<Witness>| async move { saved(c.change(|b| b.hashes.push(w))) }))
        .route("/hashes", get(|State(c): State<Shared>| async move { Json(c.books.lock().unwrap_or_else(PoisonError::into_inner).hashes.clone()) }))
        .with_state(Arc::new(custodian)))
}
