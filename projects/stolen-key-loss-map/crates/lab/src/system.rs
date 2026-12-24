//! Puts one system together: new keys, four services, the rules of a design.
use crate::clock::{now_ms, Clock};
use crate::thief::{TimedStep, ACCOUNT};
use crate::watcher::{order, read, Hand, Watcher};
use crate::wire::{new_id, public_hex, Body, Book, Order};
use crate::{child, custodian, ledger, signer, watcher};
use ed25519_dalek::SigningKey;
use lossmap_core::model::{Cap, Loss, Power};
use lossmap_core::report::{Design, Outcome, UnitKind};
use serde::Serialize;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU16, Ordering};
use std::time::Duration;
use tokio::io::AsyncWriteExt;
use tokio::process::{Child, Command};

/// Everything the four services need, with their addresses already chosen.
#[derive(Clone)]
pub struct Setup {
    pub folder: PathBuf,
    pub ledger: ledger::Config,
    pub signer: signer::Config,
    pub custodian: custodian::Config,
    pub watcher: watcher::Config,
    ports: BTreeMap<&'static str, u16>,
    mint: Option<Hand>,
}

pub const SERVICES: [&str; 4] = ["ledger", "custodian", "signer", "watcher"];

fn limit(c: Option<Cap>) -> Option<ledger::Limit> {
    c.map(|c| ledger::Limit { amount: c.amount, hours: c.hours.into() })
}

/// Below the range that the system hands to outgoing connections, so that none of those can take the
/// port between this check and the start of the service.
fn free_port() -> Result<u16, String> {
    static NEXT: std::sync::OnceLock<AtomicU16> = std::sync::OnceLock::new();
    let next = NEXT.get_or_init(|| AtomicU16::new(rand::random()));
    for _ in 0..20_000 {
        let port = 11_000 + next.fetch_add(1, Ordering::Relaxed) % 20_000;
        if std::net::TcpListener::bind(("127.0.0.1", port)).is_ok() {
            return Ok(port);
        }
    }
    Err("no free port".into())
}

fn new_key(path: &Path) -> Result<String, String> {
    let key = SigningKey::generate(&mut rand::rngs::OsRng);
    std::fs::write(path, hex::encode(key.to_bytes())).map_err(|e| format!("{}: {e}", path.display()))?;
    Ok(public_hex(&key))
}

impl Setup {
    pub fn new(design: &Design, fault: Option<ledger::Fault>) -> Result<Setup, String> {
        let system = new_id();
        let folder = std::env::temp_dir().join(format!("lossmap-{system}"));
        let make = |name: &str| std::fs::create_dir_all(folder.join(name)).map_err(|e| e.to_string());
        make("signer")?;
        make("custodian")?;
        let mut ports = BTreeMap::new();
        for name in ["ledger", "custodian", "signer"] {
            ports.insert(name, free_port()?);
        }
        let url = |name: &str| format!("http://127.0.0.1:{}", ports[name]);

        let rules = &design.description.rules;
        let mut roles: BTreeMap<String, Vec<String>> = BTreeMap::new();
        let mut logins = BTreeMap::new();
        let mut may_ask: BTreeMap<String, Vec<String>> = BTreeMap::new();
        let mut hands: BTreeMap<String, Hand> = BTreeMap::new();
        for unit in design.units.iter().filter(|u| u.kind == UnitKind::Key) {
            let public = new_key(&folder.join("signer").join(format!("{}.key", unit.id)))?;
            let mut names: Vec<String> = unit.signers.iter().map(|s| s.name.clone()).collect();
            // The company's own holder, not the one that enters from outside.
            let own = unit.signers.iter().find(|s| s.from_outside.is_empty()).map_or_else(|| unit.holder.clone(), |s| s.name.clone());
            if !names.contains(&own) {
                names.push(own.clone());
            }
            for name in &names {
                logins.entry(name.clone()).or_insert_with(new_id);
            }
            may_ask.insert(unit.id.clone(), names);
            for power in unit.powers.iter() {
                roles.entry(power.word().into()).or_default().push(public.clone());
                hands.entry(power.word().into()).or_insert_with(|| Hand {
                    login: own.clone(),
                    password: logins[&own].clone(),
                    key: unit.id.clone(),
                    role: power.word().into(),
                });
            }
        }
        let custodian_public = new_key(&folder.join("custodian").join("custodian.key"))?;
        let every = rules.compare_minutes.map(u64::from);
        let hand = |p: Power| hands.get(p.word()).cloned();
        Ok(Setup {
            ledger: ledger::Config {
                system: system.clone(),
                roles,
                mint: limit(rules.mint),
                redeem: limit(rules.redeem),
                swap: limit(rules.swap.map(|s| s.0)),
                swap_below_percent: rules.swap.map_or(0, |s| s.1).into(),
                window: limit(rules.window),
                price_step_percent: rules.price.step_percent.into(),
                price_every_hours: rules.price.every_hours.into(),
                price_waits_hours: rules.price.waits_hours.into(),
                price_max_age_hours: rules.price.max_age_hours.into(),
                emergency_signatures: rules.emergency.map_or(0, |e| e.signatures),
                emergency_lowest: rules.emergency.map_or(1, |e| e.lowest),
                admin_waits_hours: rules.admin_waits.unwrap_or(0).into(),
                compared_within_minutes: every.map(|e| 2 * e),
                fault,
            },
            signer: signer::Config {
                folder: folder.join("signer"),
                keys: may_ask.keys().cloned().collect(),
                custodian: url("custodian"),
                logins,
                may_ask,
            },
            custodian: custodian::Config {
                folder: folder.join("custodian"),
                ledger: url("ledger"),
                bonds_at_start: ledger::START.iter().map(|(_, t)| t).sum(),
            },
            watcher: watcher::Config {
                system,
                ledger: url("ledger"),
                signer: url("signer"),
                custodian: url("custodian"),
                custodian_public,
                every_minutes: every,
                cancel_after_hours: rules.cancelled_within.map(u64::from),
                compare: hand(Power::Compare),
                price: hand(Power::Price),
                stop: hand(Power::Stop),
            },
            mint: hand(Power::Mint),
            folder,
            ports,
        })
    }

    pub fn url(&self, service: &str) -> String {
        format!("http://127.0.0.1:{}", self.ports.get(service).copied().unwrap_or(0))
    }

    /// The key files that come with what was stolen.
    pub fn files(&self, design: &Design, stolen: &[String]) -> BTreeMap<String, PathBuf> {
        let names = design.units.iter().filter(|u| stolen.contains(&u.id)).flat_map(|u| u.files.clone());
        names.map(|f| (f.clone(), self.folder.join("signer").join(format!("{f}.key")))).collect()
    }

    pub async fn router(&self, service: &str, clock: Clock) -> Result<axum::Router, String> {
        match service {
            "ledger" => Ok(ledger::router(self.ledger.clone(), clock)),
            "custodian" => custodian::router(self.custodian.clone(), clock),
            _ => signer::router(self.signer.clone(), clock),
        }
    }
}

/// What the thief really got, read from the ledger's accounts.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct Measured(pub Loss);

pub fn measure(book: &Book) -> Measured {
    if book.over_cap {
        return Measured(Loss::NoLimit);
    }
    let thief = book.accounts.iter().find(|a| a.name == ACCOUNT).cloned().unwrap_or_default();
    Measured(Loss::Amount((thief.tokens + thief.paid_out).saturating_sub(thief.paid_in)))
}

pub fn timed(outcome: &Outcome) -> Vec<TimedStep> {
    outcome
        .steps
        .iter()
        .filter_map(|s| Some(TimedStep { n: s.n?, hour: s.hour.into(), action: s.action.clone()?, key: s.key.clone() }))
        .collect()
}

/// The services as tasks of this process, each on its own socket, with a clock that tests move.
pub struct Local {
    pub setup: Setup,
    pub clock: Clock,
    pub http: reqwest::Client,
    watcher: Watcher,
    tasks: Vec<tokio::task::JoinHandle<()>>,
    /// Run every single comparison instead of only those that can change something.
    pub every_round: bool,
}

impl Local {
    pub async fn start(design: &Design, fault: Option<ledger::Fault>) -> Result<Local, String> {
        let setup = Setup::new(design, fault)?;
        let clock = Clock::manual();
        let mut tasks = Vec::new();
        for service in ["ledger", "custodian", "signer"] {
            let listener = tokio::net::TcpListener::bind(("127.0.0.1", setup.ports[service])).await.map_err(|e| e.to_string())?;
            let router = setup.router(service, clock.clone()).await?;
            tasks.push(tokio::spawn(async move {
                axum::serve(listener, router).await.ok();
            }));
        }
        let mut watcher = Watcher::new(setup.watcher.clone(), clock.clone());
        watcher.round().await?;
        Ok(Local { setup, clock, http: reqwest::Client::new(), watcher, tasks, every_round: false })
    }

    pub async fn book(&self) -> Result<Book, String> {
        read(&self.http, &format!("{}/book", self.setup.url("ledger"))).await
    }

    /// Moves the clock. Of the comparisons on the way the first and the last are run: between them nobody
    /// acts, so the others see the same books. `every_round` runs them all.
    pub async fn advance(&mut self, to: u64) -> Result<(), String> {
        let every = self.setup.watcher.every_minutes.unwrap_or(60);
        let first = (self.clock.minute() / every + 1) * every;
        let last = to / every * every;
        let mut at = first;
        while at <= last {
            self.clock.set(at);
            self.watcher.round().await?;
            at = if self.every_round || at == last { at + every } else { last };
        }
        self.clock.set(to);
        Ok(())
    }
}

impl Drop for Local {
    fn drop(&mut self) {
        self.tasks.iter().for_each(tokio::task::JoinHandle::abort);
        std::fs::remove_dir_all(&self.setup.folder).ok();
    }
}

/// The services as four processes of their own, on a live clock.
pub struct Processes {
    pub setup: Setup,
    pub clock: Clock,
    pub http: reqwest::Client,
    program: PathBuf,
    running: BTreeMap<&'static str, Child>,
}

impl Processes {
    /// `program` must hand its arguments to `child::run`.
    pub async fn start(program: &Path, design: &Design, ms_per_hour: u64) -> Result<Processes, String> {
        let setup = Setup::new(design, None)?;
        let clock = Clock::Live { start_ms: now_ms() + 300, ms_per_hour };
        let http = reqwest::Client::builder().timeout(Duration::from_secs(2)).build().map_err(|e| e.to_string())?;
        let mut p = Processes { setup, clock, http, program: program.into(), running: BTreeMap::new() };
        for service in SERVICES {
            p.start_service(service).await?;
        }
        Ok(p)
    }

    pub fn is_running(&self, service: &str) -> bool {
        self.running.contains_key(service)
    }

    pub async fn start_service(&mut self, service: &'static str) -> Result<(), String> {
        if self.is_running(service) {
            return Ok(());
        }
        let task = child::Service::from_setup(&self.setup, service, &self.clock);
        let process = child::spawn(&self.program, service, &task).await?;
        self.running.insert(service, process);
        if service == "watcher" {
            return Ok(());
        }
        let address = ("127.0.0.1", self.setup.ports[service]);
        for _ in 0..200 {
            if tokio::net::TcpStream::connect(address).await.is_ok() {
                return Ok(());
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        Err(format!("the {service} did not start"))
    }

    pub async fn kill(&mut self, service: &str) {
        if let Some(mut process) = self.running.remove(service) {
            process.kill().await.ok();
        }
    }

    pub async fn book(&self) -> Result<Book, String> {
        read(&self.http, &format!("{}/book", self.setup.url("ledger"))).await
    }

    /// The honest way: a customer's bond arrives at the custodian, then the mint service creates tokens.
    pub async fn mint_with_a_bond(&self, amount: u64) -> Result<String, String> {
        let hand = self.setup.mint.as_ref().ok_or("nobody may create tokens")?;
        let deposit = self.http.post(format!("{}/deposit", self.setup.url("custodian"))).json(&serde_json::json!({ "bonds": amount }));
        deposit.send().await.map_err(|_| "The custodian does not answer, so no bond can be deposited.".to_string())?;
        let mint = Order::Mint { to: "customer-1".into(), amount };
        let body = Body { system: self.setup.ledger.system.clone(), id: new_id(), minute: self.clock.minute(), order: mint };
        order(&self.http, &self.setup.url("signer"), &self.setup.url("ledger"), hand, &body).await.map_err(|e| format!("The ledger answers: {e}"))
    }
}

impl Drop for Processes {
    fn drop(&mut self) {
        // The children also end by themselves when their input closes.
        for process in self.running.values_mut() {
            process.start_kill().ok();
        }
        std::fs::remove_dir_all(&self.setup.folder).ok();
    }
}

pub(crate) async fn give(process: &mut Child, text: &str) -> Result<(), String> {
    let input = process.stdin.as_mut().ok_or("no input")?;
    input.write_all(text.as_bytes()).await.map_err(|e| e.to_string())?;
    input.write_all(b"\n").await.map_err(|e| e.to_string())?;
    input.flush().await.map_err(|e| e.to_string())
}

pub(crate) fn command(program: &Path, role: &str) -> Command {
    let mut c = Command::new(program);
    // Nothing is inherited: the thief must not find anything in the environment.
    c.args([child::FLAG, role]).env_clear().stdin(std::process::Stdio::piped()).kill_on_drop(true);
    c
}
