//! Compares tokens with the custodian's statement, raises the alarm and pauses. It also does the two
//! routine jobs of the company: it keeps a true price fresh and cancels an announced admin change.
use lossmap_core::model::thousands;
use crate::clock::Clock;
use crate::signer::Ask;
use crate::wire::{new_id, verify, Body, Book, Order, Refusal, RoleSignature, Signed, Statement};
use serde::{Deserialize, Serialize};
use std::time::Duration;

/// Whose login asks the signer for which role, and with which key.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Hand {
    pub login: String,
    pub password: String,
    pub key: String,
    pub role: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    pub system: String,
    pub ledger: String,
    pub signer: String,
    pub custodian: String,
    pub custodian_public: String,
    pub every_minutes: Option<u64>,
    pub cancel_after_hours: Option<u64>,
    pub compare: Option<Hand>,
    pub price: Option<Hand>,
    pub stop: Option<Hand>,
}

pub struct Watcher {
    config: Config,
    clock: Clock,
    http: reqwest::Client,
    missed: u32,
}

#[derive(Deserialize)]
struct SignedStatement {
    body: String,
    signature: String,
}

/// Asks the signer for a signature and sends the order to the ledger.
pub async fn order(http: &reqwest::Client, signer: &str, ledger: &str, hand: &Hand, body: &Body) -> Result<String, String> {
    let text = serde_json::to_string(body).map_err(|e| e.to_string())?;
    let ask = Ask { login: hand.login.clone(), password: hand.password.clone(), key: hand.key.clone(), body: text.clone() };
    let answer = post(http, &format!("{signer}/sign"), &ask).await?;
    let signature = answer.get("signature").and_then(|s| s.as_str()).unwrap_or_default().to_string();
    let signed = Signed { body: text, signatures: vec![RoleSignature { role: hand.role.clone(), signature }] };
    let answer = post(http, &format!("{ledger}/act"), &signed).await?;
    Ok(answer.get("ok").and_then(|s| s.as_str()).unwrap_or_default().to_string())
}

pub async fn post(http: &reqwest::Client, url: &str, body: &impl Serialize) -> Result<serde_json::Value, String> {
    let r = http.post(url).json(body).send().await.map_err(|_| "no answer".to_string())?;
    let ok = r.status().is_success();
    let text = r.text().await.map_err(|_| "no answer".to_string())?;
    if ok {
        return serde_json::from_str(&text).map_err(|e| e.to_string());
    }
    Err(serde_json::from_str::<Refusal>(&text).map_or(text, |r| r.error))
}

pub async fn read<T: serde::de::DeserializeOwned>(http: &reqwest::Client, url: &str) -> Result<T, String> {
    let r = http.get(url).send().await.map_err(|_| "no answer".to_string())?;
    if !r.status().is_success() {
        return Err(format!("answer {}", r.status()));
    }
    r.json().await.map_err(|e| e.to_string())
}

impl Watcher {
    pub fn new(config: Config, clock: Clock) -> Watcher {
        // On the live clock a late answer is a missing one. A clock moved by hand does not run on meanwhile.
        let patience = match clock {
            Clock::Live { .. } => Duration::from_millis(400),
            Clock::Manual(_) => Duration::from_secs(60),
        };
        let http = reqwest::Client::builder().timeout(patience).build().unwrap_or_default();
        Watcher { config, clock, http, missed: 0 }
    }

    async fn send(&self, hand: &Option<Hand>, order_: Order) -> Result<String, String> {
        let Some(hand) = hand else { return Err("no key for this".into()) };
        let body = Body { system: self.config.system.clone(), id: new_id(), minute: self.clock.minute(), order: order_ };
        order(&self.http, &self.config.signer, &self.config.ledger, hand, &body).await
    }

    async fn statement(&self) -> Result<Statement, String> {
        let s: SignedStatement = read(&self.http, &format!("{}/statement", self.config.custodian)).await?;
        if !verify(&self.config.custodian_public, &s.body, &s.signature) {
            return Err("the statement is not signed by the custodian".into());
        }
        let statement: Statement = serde_json::from_str(&s.body).map_err(|e| e.to_string())?;
        if self.clock.minute().abs_diff(statement.minute) > 15 {
            return Err("the statement is old".into());
        }
        Ok(statement)
    }

    /// One round: the routine jobs, then the comparison.
    pub async fn round(&mut self) -> Result<(), String> {
        let book: Book = read(&self.http, &format!("{}/book", self.config.ledger)).await?;
        let hour = book.minute / 60;
        if let (Some(after), Some(queued)) = (self.config.cancel_after_hours, book.change_queued) {
            if hour > queued + after {
                self.send(&self.config.stop, Order::Cancel).await?;
            }
        }
        // Only a true price is kept fresh. A wrong one is left for people to look at.
        if book.price == 10_000 && book.pending_price.is_none() && book.price_hour < hour && self.config.price.is_some() {
            self.send(&self.config.price, Order::Price { price: book.price }).await?;
        }
        if self.config.every_minutes.is_none() {
            return Ok(());
        }
        let (matches, says) = match self.statement().await {
            Ok(s) => {
                self.missed = 0;
                let price = book.price == s.price && book.pending_price.is_none_or(|(p, _)| p == s.price);
                if book.tokens > s.bonds {
                    (false, format!("{} tokens, but only {} bonds", thousands(book.tokens), thousands(s.bonds)))
                } else if !price {
                    (false, "The price is not the custodian's price".to_string())
                } else {
                    (true, "Tokens, bonds and price match".to_string())
                }
            }
            Err(_) => {
                self.missed += 1;
                if self.missed < 2 {
                    return Ok(());
                }
                (false, format!("{} statements of the custodian are missing. Silence is not a match", self.missed))
            }
        };
        self.send(&self.config.compare, Order::Compared { matches, says }).await.map(|_| ())
    }

    pub async fn run(mut self) {
        let every = self.config.every_minutes.unwrap_or(15);
        loop {
            // A failed round is tried again at the next time; meanwhile the ledger's own time limit counts.
            let _ = self.round().await;
            let next = (self.clock.minute() / every + 1) * every;
            tokio::time::sleep(Duration::from_millis(self.clock.ms_until(next).max(1))).await;
        }
    }
}
