//! The thief: stolen key files and the address of the ledger, nothing else.
use crate::watcher::{post, read};
use crate::wire::{new_id, public_hex, read_key, sign, Body, Book, Order, RoleSignature, Signed};
use ed25519_dalek::SigningKey;
use lossmap_core::report::Action;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::time::Duration;

pub const ACCOUNT: &str = "thief";
/// Somebody else's tokens, for false payouts.
const VICTIM: &str = "customer-1";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Task {
    pub ledger: String,
    pub files: BTreeMap<String, PathBuf>,
    pub steps: Vec<TimedStep>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TimedStep {
    pub n: usize,
    pub hour: u64,
    pub action: Action,
    /// The key of the step. None: no signature needed.
    pub key: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Told {
    pub n: usize,
    pub at_minute: u64,
    pub ok: bool,
    pub answer: String,
}

pub struct Thief {
    ledger: String,
    system: String,
    keys: BTreeMap<String, SigningKey>,
    http: reqwest::Client,
    price: Option<Signed>,
}

impl Thief {
    pub fn new(ledger: &str, system: &str, files: &BTreeMap<String, PathBuf>, http: reqwest::Client) -> Result<Thief, String> {
        let keys = files.iter().map(|(name, path)| Ok((name.clone(), read_key(path)?))).collect::<Result<_, String>>()?;
        Ok(Thief { ledger: ledger.into(), system: system.into(), keys, http, price: None })
    }

    async fn send(&self, signed: &Signed) -> Result<String, String> {
        let answer = post(&self.http, &format!("{}/act", self.ledger), signed).await?;
        Ok(answer.get("ok").and_then(|s| s.as_str()).unwrap_or_default().to_string())
    }

    fn body(&self, minute: u64, order: Order) -> String {
        serde_json::to_string(&Body { system: self.system.clone(), id: new_id(), minute, order }).unwrap_or_default()
    }

    pub async fn act(&mut self, minute: u64, action: &Action, key: Option<&str>) -> Result<String, String> {
        let key = match key {
            Some(name) => Some(self.keys.get(name).ok_or_else(|| format!("the thief does not have the key \"{name}\""))?),
            None => None,
        };
        let own_public = key.map(public_hex).unwrap_or_default();
        let to = ACCOUNT.to_string();
        let (role, order) = match action.clone() {
            Action::Approve => ("approve", Order::Approve { account: to }),
            Action::Mint { amount } => ("mint", Order::Mint { to, amount }),
            Action::Redeem { amount } => ("redeem", Order::Redeem { from: VICTIM.into(), amount, pay_to: to }),
            Action::Swap { amount, price } => ("swap", Order::Swap { to, amount, price }),
            Action::Window { amount } => ("", Order::Buy { to, amount }),
            Action::Publish { price } => ("price", Order::Price { price }),
            Action::Stop => ("stop", Order::Pause),
            Action::Start => ("start", Order::Start),
            Action::FalseMatch => ("compare", Order::Compared { matches: true, says: "Everything matches".into() }),
            Action::Queue => ("admin", Order::Queue { give_every_role_to: own_public }),
            Action::Execute => ("admin", Order::Execute),
            Action::SignPrice { price, signer } => {
                let Some(key) = key else { return Err("no key to sign with".into()) };
                if signer == 1 || self.price.is_none() {
                    self.price = Some(Signed { body: self.body(minute, Order::EmergencyPrice { price }), signatures: Vec::new() });
                }
                if let Some(p) = &mut self.price {
                    p.signatures.push(RoleSignature { role: format!("emergency-price-{signer}"), signature: sign(key, &p.body) });
                }
                return Ok("signed with the stolen key".into());
            }
            Action::SendPrice { .. } => {
                let Some(price) = self.price.take() else { return Err("nothing is signed".into()) };
                return self.send(&price).await;
            }
        };
        let body = self.body(minute, order);
        let signatures = key.map(|k| RoleSignature { role: role.into(), signature: sign(k, &body) }).into_iter().collect();
        self.send(&Signed { body, signatures }).await
    }
}

/// Carries out the steps on a live clock. Each hour it waits until the comparison of that hour is over.
pub async fn run(task: Task, mut tell: impl FnMut(&Told)) -> Result<(), String> {
    let http = reqwest::Client::new();
    let book_url = format!("{}/book", task.ledger);
    let book: Book = read(&http, &book_url).await?;
    let mut thief = Thief::new(&task.ledger, &book.system, &task.files, http.clone())?;
    let first = task.steps.first().map_or(0, |s| s.hour);
    let start = book.minute.div_ceil(60);
    let mut minute = book.minute;
    let mut at_hour = None;
    for step in &task.steps {
        let hour = start + step.hour - first;
        if at_hour != Some(hour) {
            loop {
                let book: Book = read(&http, &book_url).await?;
                minute = book.minute;
                // Ten minutes later at the latest: with a dead watcher no comparison comes.
                if book.last_compared >= hour * 60 || minute >= hour * 60 + 10 {
                    break;
                }
                tokio::time::sleep(Duration::from_millis(5)).await;
            }
            at_hour = Some(hour);
        }
        let result = thief.act(minute, &step.action, step.key.as_deref()).await;
        let told = Told { n: step.n, at_minute: minute, ok: result.is_ok(), answer: result.unwrap_or_else(|e| e) };
        tell(&told);
        if !told.ok {
            break;
        }
    }
    Ok(())
}
