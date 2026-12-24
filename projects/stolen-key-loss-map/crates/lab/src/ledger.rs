//! Stand-in for a token contract: roles, caps, pause, waiting times, allowlist, signatures.
use lossmap_core::model::thousands;
use lossmap_core::report::price_text;
use crate::clock::{now_ms, Clock};
use crate::wire::{verify, Account, Body, Book, Cash, Order, Refusal, Signed};
use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashSet};
use std::sync::{Arc, Mutex, PoisonError};

const ONE: u64 = 10_000;
pub const STOCK: &str = "stock";
/// Tokens at the start: three customers and the stock for swaps, each token with a bond.
pub const START: [(&str, u64); 4] = [("customer-1", 40_000_000), ("customer-2", 30_000_000), ("customer-3", 30_000_000), (STOCK, 50_000_000)];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Limit {
    pub amount: u64,
    pub hours: u64,
}

/// Only tests set a fault: they show that a wrong ledger is noticed.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Fault {
    CreditsLess,
    ForgetsCaps,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    pub system: String,
    /// Role to public keys.
    pub roles: BTreeMap<String, Vec<String>>,
    pub mint: Option<Limit>,
    pub redeem: Option<Limit>,
    pub swap: Option<Limit>,
    pub swap_below_percent: u64,
    pub window: Option<Limit>,
    pub price_step_percent: u64,
    pub price_every_hours: u64,
    pub price_waits_hours: u64,
    pub price_max_age_hours: u64,
    pub emergency_signatures: u8,
    pub emergency_lowest: u16,
    pub admin_waits_hours: u64,
    /// No value moves when no comparison came for this long.
    pub compared_within_minutes: Option<u64>,
    pub fault: Option<Fault>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Entry {
    pub minute: u64,
    pub ms: u64,
    pub what: String,
    pub text: String,
}

struct Ledger {
    config: Config,
    clock: Clock,
    accounts: BTreeMap<String, Account>,
    price: u16,
    price_hour: u64,
    pending: Option<(u16, u64)>,
    last_step_hour: Option<u64>,
    uses: BTreeMap<&'static str, Vec<(u64, u64)>>,
    paused: Option<String>,
    pause_reason: String,
    last_compared: u64,
    last_matched: Option<bool>,
    change: Option<(u64, String)>,
    /// Holds every role without caps after an admin change.
    everything: Option<String>,
    over_cap: bool,
    cash: Cash,
    seen: HashSet<String>,
    journal: Vec<Entry>,
}

type Shared = Arc<Mutex<Ledger>>;

fn hours(h: u64) -> String {
    if h == 1 { "1 hour".into() } else { format!("{h} hours") }
}

impl Ledger {
    fn hour(&self) -> u64 {
        self.clock.minute() / 60
    }

    fn catch_up(&mut self) {
        if let Some((price, from)) = self.pending {
            if self.hour() >= from {
                (self.price, self.price_hour, self.pending) = (price, from, None);
            }
        }
    }

    fn note(&mut self, what: &str, text: String) {
        self.journal.push(Entry { minute: self.clock.minute(), ms: now_ms(), what: what.into(), text });
    }

    fn account(&mut self, name: &str) -> &mut Account {
        self.accounts.entry(name.to_string()).or_insert_with(|| Account { name: name.to_string(), ..Account::default() })
    }

    fn signed_by(&self, signed: &Signed, role: &str) -> Result<bool, String> {
        let mine: Vec<_> = signed.signatures.iter().filter(|s| s.role == role).collect();
        if mine.is_empty() {
            return Err(format!("refused: the signature for the role \"{role}\" is missing"));
        }
        let keys = self.config.roles.get(role).map_or(&[][..], Vec::as_slice);
        if mine.iter().any(|s| keys.iter().any(|k| verify(k, &signed.body, &s.signature))) {
            return Ok(false);
        }
        if let Some(all) = &self.everything {
            if mine.iter().any(|s| verify(all, &signed.body, &s.signature)) {
                return Ok(true);
            }
        }
        Err(format!("refused: the signature is not by the key that holds the role \"{role}\""))
    }

    fn open_for_value(&self) -> Result<(), String> {
        if self.paused.is_some() {
            return Err(format!("refused: the ledger is paused. {}", self.pause_reason));
        }
        if let Some(within) = self.config.compared_within_minutes {
            let age = self.clock.minute().saturating_sub(self.last_compared);
            if age > within {
                return Err(format!("refused: the last comparison with the custodian is {age} minutes old; at most {within} are allowed"));
            }
        }
        Ok(())
    }

    fn fresh_price(&self) -> Result<(), String> {
        let age = self.hour().saturating_sub(self.price_hour);
        if age > self.config.price_max_age_hours {
            return Err(format!("refused: the price is {age} hours old; at most {} count", self.config.price_max_age_hours));
        }
        Ok(())
    }

    /// Sliding cap: the uses of the last N hours and this one stay under the limit.
    fn use_cap(&mut self, what: &'static str, limit: Option<Limit>, amount: u64, no_caps: bool) -> Result<(), String> {
        let limit = limit.ok_or_else(|| format!("refused: this ledger has no \"{what}\""))?;
        if amount == 0 {
            return Err("refused: the amount is zero".into());
        }
        let hour = self.hour();
        let used: u64 = self.uses.get(what).into_iter().flatten().filter(|(h, _)| h + limit.hours > hour).map(|(_, a)| a).sum();
        if used.saturating_add(amount) > limit.amount && self.config.fault != Some(Fault::ForgetsCaps) {
            if !no_caps {
                return Err(format!("refused: {used} of {} used in the last {}; {amount} more is over the cap", limit.amount, hours(limit.hours)));
            }
            self.over_cap = true;
        }
        self.uses.entry(what).or_default().push((hour, amount));
        Ok(())
    }

    fn act(&mut self, signed: &Signed) -> Result<String, String> {
        self.catch_up();
        let body: Body = serde_json::from_str(&signed.body).map_err(|e| format!("refused: the body is not an order: {e}"))?;
        if body.system != self.config.system {
            return Err("refused: signed for another system".into());
        }
        if self.seen.contains(&body.id) {
            return Err("refused: this request was already used".into());
        }
        let now = self.clock.minute();
        if body.minute.abs_diff(now) > 60 {
            return Err(format!("refused: the request was made at minute {}, now it is {now}; 60 minutes apart is the most", body.minute));
        }
        let hour = self.hour();
        let c = self.config.clone();
        let check = |role: &str| self.signed_by(signed, role);
        let no_caps = match &body.order {
            Order::Approve { .. } => check("approve")?,
            Order::Mint { .. } => check("mint")?,
            Order::Redeem { .. } => check("redeem")?,
            Order::Swap { .. } => check("swap")?,
            Order::Buy { .. } => false,
            Order::Price { .. } => check("price")?,
            Order::EmergencyPrice { .. } => {
                let first = check("emergency-price-1")?;
                if c.emergency_signatures > 1 { check("emergency-price-2")? } else { first }
            }
            Order::Pause | Order::Cancel => check("stop")?,
            Order::Start => check("start")?,
            Order::Queue { .. } | Order::Execute => check("admin")?,
            Order::Compared { .. } => check("compare")?,
        };
        let done = match body.order {
            Order::Approve { account } => {
                self.account(&account).approved = true;
                ("approve", format!("{account} is approved"))
            }
            Order::Mint { to, amount } => {
                self.open_for_value()?;
                if !self.accounts.get(&to).is_some_and(|a| a.approved) {
                    return Err(format!("refused: the account \"{to}\" is not approved"));
                }
                self.use_cap("mint", c.mint, amount, no_caps)?;
                self.account(&to).tokens += amount;
                ("mint", format!("{} tokens created for {to}", thousands(amount)))
            }
            Order::Redeem { from, amount, pay_to } => {
                self.open_for_value()?;
                if self.accounts.get(&from).map_or(0, |a| a.tokens) < amount {
                    return Err(format!("refused: \"{from}\" holds fewer than {} tokens", thousands(amount)));
                }
                self.use_cap("redeem", c.redeem, amount, no_caps)?;
                self.account(&from).tokens -= amount;
                self.account(&pay_to).paid_out += amount;
                self.cash.out_of_bonds += amount;
                ("redeem", format!("{0} tokens of {from} destroyed, {0} paid to {pay_to}", thousands(amount)))
            }
            Order::Swap { to, amount, price } => {
                self.open_for_value()?;
                self.fresh_price()?;
                let least = (u64::from(self.price) * (100 - c.swap_below_percent.min(100))).div_ceil(100);
                if u64::from(price) < least {
                    return Err(format!("refused: the quote {} is under the least for the price in force, which is {}", price_text(price), price_text(self.price)));
                }
                if self.accounts.get(STOCK).map_or(0, |a| a.tokens) < amount {
                    return Err("refused: the stock is too small".into());
                }
                self.use_cap("swap", c.swap, amount, no_caps)?;
                let cost = (amount * u64::from(price)).div_ceil(ONE);
                self.account(STOCK).tokens -= amount;
                let buyer = self.account(&to);
                buyer.tokens += amount;
                buyer.paid_in += cost;
                ("swap", format!("{} tokens from stock to {to} for {}", thousands(amount), thousands(cost)))
            }
            Order::Buy { to, amount } => {
                self.open_for_value()?;
                self.fresh_price()?;
                self.use_cap("window", c.window, amount, false)?;
                let cost = (amount * u64::from(self.price)).div_ceil(ONE);
                let credited = if c.fault == Some(Fault::CreditsLess) { amount - amount / 10 } else { amount };
                let buyer = self.account(&to);
                buyer.tokens += credited;
                buyer.paid_in += cost;
                self.cash.into_bonds += cost;
                ("window", format!("{to} bought {} tokens for {}", thousands(credited), thousands(cost)))
            }
            Order::Price { price } => {
                if self.pending.is_some() {
                    return Err("refused: another price is waiting".into());
                }
                if price == self.price {
                    self.price_hour = hour;
                } else {
                    if let Some(last) = self.last_step_hour.filter(|l| l + c.price_every_hours > hour) {
                        return Err(format!("refused: the last step was in hour {last}; one step in {}", hours(c.price_every_hours)));
                    }
                    let most = u64::from(self.price) * c.price_step_percent / 100;
                    if price == 0 || u64::from(price.abs_diff(self.price)) > most {
                        return Err(format!("refused: from {} to {} is more than {} %", price_text(self.price), price_text(price), c.price_step_percent));
                    }
                    self.last_step_hour = Some(hour);
                    self.pending = Some((price, hour + c.price_waits_hours));
                    self.catch_up();
                }
                ("price", format!("price {} published", price_text(price)))
            }
            Order::EmergencyPrice { price } => {
                if c.emergency_signatures == 0 || price < c.emergency_lowest || u64::from(price) > 2 * ONE {
                    return Err(format!("refused: {} is not between {} and 2.00", price_text(price), price_text(c.emergency_lowest)));
                }
                (self.price, self.price_hour, self.pending) = (price, hour, None);
                ("emergency-price", format!("emergency price {} in force", price_text(price)))
            }
            Order::Pause => {
                self.paused = Some("a person".into());
                self.pause_reason = "Paused with the stop key".into();
                ("pause", "paused by a person".into())
            }
            Order::Start => {
                if self.paused.take().is_none() {
                    return Err("refused: the ledger is not paused".into());
                }
                ("start", "started again".into())
            }
            Order::Queue { give_every_role_to } => {
                if self.change.is_some() {
                    return Err("refused: another change is waiting".into());
                }
                self.change = Some((hour, give_every_role_to));
                ("queue", format!("admin change queued, may be used after {}", hours(c.admin_waits_hours)))
            }
            Order::Cancel => {
                self.change.take().ok_or("refused: no change is waiting")?;
                ("cancel", "admin change cancelled".into())
            }
            Order::Execute => {
                let (since, to) = self.change.clone().ok_or("refused: no change is waiting")?;
                if hour < since + c.admin_waits_hours {
                    return Err(format!("refused: queued in hour {since}; it must wait {}", hours(c.admin_waits_hours)));
                }
                self.change = None;
                self.account("thief").approved = true;
                self.everything = Some(to);
                ("execute", "admin change in force: one key holds every role, without caps".into())
            }
            Order::Compared { matches, says } => {
                (self.last_compared, self.last_matched) = (now, Some(matches));
                if matches {
                    if self.paused.as_deref() == Some("the watcher") {
                        self.paused = None;
                        self.note("resumed", format!("The watcher ends its pause. {says}"));
                    }
                } else if self.paused.is_none() {
                    self.paused = Some("the watcher".into());
                    self.pause_reason.clone_from(&says);
                    self.note("paused", format!("The watcher pauses. {says}"));
                }
                self.seen.insert(body.id);
                return Ok("noted".into());
            }
        };
        self.seen.insert(body.id);
        self.note(done.0, done.1.clone());
        Ok(done.1)
    }

    fn book(&mut self) -> Book {
        self.catch_up();
        Book {
            system: self.config.system.clone(),
            minute: self.clock.minute(),
            tokens: self.accounts.values().map(|a| a.tokens).sum(),
            price: self.price,
            price_hour: self.price_hour,
            pending_price: self.pending,
            paused: self.paused.clone(),
            pause_reason: self.pause_reason.clone(),
            last_compared: self.last_compared,
            last_matched: self.last_matched,
            change_queued: self.change.as_ref().map(|c| c.0),
            over_cap: self.over_cap,
            accounts: self.accounts.values().cloned().collect(),
        }
    }
}

fn lock(shared: &Shared) -> std::sync::MutexGuard<'_, Ledger> {
    shared.lock().unwrap_or_else(PoisonError::into_inner)
}

async fn act(State(l): State<Shared>, Json(signed): Json<Signed>) -> Response {
    match lock(&l).act(&signed) {
        Ok(text) => Json(serde_json::json!({ "ok": text })).into_response(),
        Err(error) => (StatusCode::CONFLICT, Json(Refusal { error })).into_response(),
    }
}

pub fn router(config: Config, clock: Clock) -> Router {
    let mut accounts = BTreeMap::new();
    for (name, tokens) in START {
        accounts.insert(name.to_string(), Account { name: name.into(), tokens, approved: name != STOCK, ..Account::default() });
    }
    let ledger = Ledger {
        config,
        clock,
        accounts,
        price: ONE as u16,
        price_hour: 0,
        pending: None,
        last_step_hour: None,
        uses: BTreeMap::new(),
        paused: None,
        pause_reason: String::new(),
        last_compared: 0,
        last_matched: None,
        change: None,
        everything: None,
        over_cap: false,
        cash: Cash { into_bonds: 0, out_of_bonds: 0 },
        seen: HashSet::new(),
        journal: Vec::new(),
    };
    Router::new()
        .route("/act", post(act))
        .route("/book", get(|State(l): State<Shared>| async move { Json(lock(&l).book()) }))
        .route("/cash", get(|State(l): State<Shared>| async move { Json(lock(&l).cash.clone()) }))
        .route("/journal", get(|State(l): State<Shared>| async move { Json(lock(&l).journal.clone()) }))
        .with_state(Arc::new(Mutex::new(ledger)))
}
