//! One goal, two backends. "Inherited" is the code as found; "Stabilized" is the same
//! services behind an outbox, one bounded queue per service and idempotency keys.

use std::collections::{HashMap, HashSet};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tokio::sync::{mpsc, oneshot};
use tokio::time::{sleep, timeout, Instant};

use crate::store::{Delivery, Store, REWARD_POOL};
use crate::wallet::proto::wallet_client::WalletClient;
use crate::wallet::proto::CreditRequest;
use crate::wallet::{self, CALL_DEADLINE};

type Error = Box<dyn std::error::Error + Send + Sync>;

pub const FANS: usize = 20;
pub const REWARD: i64 = 10;
pub const LIVE_BUDGET_MS: u64 = 300;
pub const QUEUE_CAPACITY: usize = 4;
const SLOW_PUSH: Duration = Duration::from_millis(60);
const EVENT_ID: &str = "goal-4471";
const CRASH_AFTER: usize = 7;

#[derive(Clone, Copy, Debug, Default, Deserialize, Serialize)]
#[serde(default, deny_unknown_fields)]
pub struct Faults {
    pub slow_push: bool,
    pub lost_reply: bool,
    pub crash: bool,
    pub duplicate_goal: bool,
}

#[derive(Debug, Serialize)]
pub struct Check {
    pub name: &'static str,
    pub passed: bool,
    pub found: String,
}

#[derive(Debug, Serialize)]
pub struct Fan {
    pub id: String,
    pub coins: i64,
    pub pushes: u32,
}

#[derive(Debug, Serialize)]
pub struct Line {
    pub ms: u64,
    pub service: &'static str,
    pub text: String,
}

#[derive(Debug, Serialize)]
pub struct Report {
    pub checks: Vec<Check>,
    pub fans: Vec<Fan>,
    pub log: Vec<Line>,
}

#[derive(Default)]
struct Seen {
    log: Vec<Line>,
    pushes: HashMap<String, u32>,
    feed_ms: Option<u64>,
    chat_ms: Option<u64>,
}

#[derive(Clone)]
struct World {
    started: Instant,
    faults: Faults,
    store: Store,
    seen: Arc<Mutex<Seen>>,
}

impl World {
    fn seen(&self) -> std::sync::MutexGuard<'_, Seen> {
        self.seen.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    fn ms(&self) -> u64 {
        self.started.elapsed().as_millis() as u64
    }

    fn note(&self, service: &'static str, text: impl Into<String>) {
        let ms = self.ms();
        self.seen().log.push(Line {
            ms,
            service,
            text: text.into(),
        });
    }

    async fn push(&self, fan_id: &str) {
        if self.faults.slow_push {
            sleep(SLOW_PUSH).await;
        }
        *self.seen().pushes.entry(fan_id.to_string()).or_default() += 1;
    }

    fn show(&self, service: &'static str) {
        let ms = self.ms();
        {
            let mut seen = self.seen();
            let first = if service == "feed" {
                &mut seen.feed_ms
            } else {
                &mut seen.chat_ms
            };
            first.get_or_insert(ms);
        }
        self.note(service, "goal is visible to fans");
    }
}

fn fan_ids() -> Vec<String> {
    (1..=FANS).map(|n| format!("fan-{n:02}")).collect()
}

async fn credit_once(
    client: &mut WalletClient<tonic::transport::Channel>,
    fan_id: &str,
    key: &str,
) -> Option<bool> {
    let call = client.credit(CreditRequest {
        fan_id: fan_id.to_string(),
        coins: REWARD,
        idempotency_key: key.to_string(),
    });
    match timeout(CALL_DEADLINE, call).await {
        Ok(Ok(reply)) => Some(reply.into_inner().replayed),
        _ => None,
    }
}

async fn credit_with_retry(
    world: &World,
    client: &mut WalletClient<tonic::transport::Channel>,
    fan_id: &str,
    key: &str,
) -> bool {
    for _ in 0..3 {
        match credit_once(client, fan_id, key).await {
            Some(replayed) => {
                if replayed {
                    world.note(
                        "wallet",
                        format!("{fan_id}: key already used, nothing moved"),
                    );
                }
                return true;
            }
            None => world.note("wallet", format!("{fan_id}: no answer in time, sending again")),
        }
    }
    false
}

/// The inherited handler: one task, each service awaited in turn, progress kept in memory.
async fn inherited_handler(
    world: World,
    mut client: WalletClient<tonic::transport::Channel>,
    mut crash: Option<oneshot::Sender<()>>,
) {
    let fans = fan_ids();
    for fan_id in &fans {
        world.push(fan_id).await;
    }
    world.note("push", "all notifications sent");
    for (n, fan_id) in fans.iter().enumerate() {
        if n == CRASH_AFTER {
            if let Some(signal) = crash.take() {
                let _ = signal.send(());
                std::future::pending::<()>().await;
            }
        }
        credit_with_retry(&world, &mut client, fan_id, "").await;
    }
    world.note("wallet", "rewards done");
    world.show("feed");
    world.show("chat");
}

async fn run_inherited(world: &World, client: WalletClient<tonic::transport::Channel>) {
    let deliveries = if world.faults.duplicate_goal { 2 } else { 1 };
    for attempt in 0..deliveries {
        world.note("scores", format!("received {EVENT_ID}"));
        let (signal, crashed) = oneshot::channel();
        let crash = (world.faults.crash && attempt == 0).then_some(signal);
        let mut handler = tokio::spawn(inherited_handler(world.clone(), client.clone(), crash));
        tokio::select! {
            _ = &mut handler => {}
            Ok(()) = crashed => {
                handler.abort();
                world.note("handler", "process died; the work list was only in memory");
            }
        }
    }
}

/// One service's consumer. The queue is bounded, so a slow service holds back only its own feeder.
fn spawn_lane(
    world: World,
    lane: &'static str,
    client: WalletClient<tonic::transport::Channel>,
    crash: Option<oneshot::Sender<()>>,
) -> Result<tokio::task::JoinHandle<()>, Error> {
    let pending = world.store.pending(lane)?;
    let (queue, mut work) = mpsc::channel::<Delivery>(QUEUE_CAPACITY);
    let feeder = async move {
        for delivery in pending {
            if queue.send(delivery).await.is_err() {
                break;
            }
        }
    };
    let worker = async move {
        let mut client = client;
        let mut crash = crash;
        let mut done = 0;
        while let Some(delivery) = work.recv().await {
            let ok = match delivery.lane {
                "wallet" => {
                    let key = format!("{EVENT_ID}:{}", delivery.fan_id);
                    credit_with_retry(&world, &mut client, &delivery.fan_id, &key).await
                }
                "push" => {
                    world.push(&delivery.fan_id).await;
                    true
                }
                other => {
                    world.show(other);
                    true
                }
            };
            done += 1;
            // Dies between doing the work and recording it: the worst moment.
            if done == CRASH_AFTER + 1 {
                if let Some(signal) = crash.take() {
                    let _ = signal.send(());
                    std::future::pending::<()>().await;
                }
            }
            if ok {
                if let Err(error) = world.store.mark_delivered(delivery.id) {
                    world.note("outbox", error.to_string());
                }
            }
        }
        world.note(lane, "queue drained");
    };
    Ok(tokio::spawn(async move {
        tokio::join!(feeder, worker);
    }))
}

async fn run_stabilized(
    world: &World,
    client: WalletClient<tonic::transport::Channel>,
) -> Result<(), Error> {
    let mut owed: Vec<(&str, String)> = vec![("feed", "all".into()), ("chat", "all".into())];
    for fan_id in fan_ids() {
        owed.push(("push", fan_id.clone()));
        owed.push(("wallet", fan_id));
    }
    let deliveries = if world.faults.duplicate_goal { 2 } else { 1 };
    for _ in 0..deliveries {
        world.note("scores", format!("received {EVENT_ID}"));
        if world.store.accept_event(EVENT_ID, &owed)? {
            world.note("outbox", format!("saved {} deliveries", owed.len()));
        } else {
            world.note("outbox", format!("{EVENT_ID} already accepted, ignored"));
        }
    }

    let (signal, crashed) = oneshot::channel();
    let crash = world.faults.crash.then_some(signal);
    let mut wallet_lane = spawn_lane(world.clone(), "wallet", client.clone(), crash)?;
    let mut others = Vec::new();
    for lane in ["feed", "chat", "push"] {
        others.push(spawn_lane(world.clone(), lane, client.clone(), None)?);
    }
    if world.faults.crash {
        tokio::select! {
            _ = &mut wallet_lane => {}
            Ok(()) = crashed => {
                wallet_lane.abort();
                let left = world.store.pending("wallet")?.len();
                world.note("supervisor", format!("wallet consumer died; restarting with {left} still in the outbox"));
                wallet_lane = spawn_lane(world.clone(), "wallet", client.clone(), None)?;
                wallet_lane.await?;
            }
        }
    } else {
        wallet_lane.await?;
    }
    for lane in others {
        lane.await?;
    }
    Ok(())
}

fn report(world: &World) -> Result<Report, Error> {
    let mut seen = world.seen();
    let mut fans = Vec::new();
    for id in fan_ids() {
        fans.push(Fan {
            coins: world.store.balance(&id)?,
            pushes: seen.pushes.get(&id).copied().unwrap_or(0),
            id,
        });
    }
    let overpaid = fans.iter().filter(|f| f.coins > REWARD).count();
    let unpaid = fans.iter().filter(|f| f.coins < REWARD).count();
    let paid_out = -world.store.balance(REWARD_POOL)?;
    let live = seen.feed_ms.zip(seen.chat_ms).map(|(f, c)| f.max(c));
    let noisy = fans.iter().filter(|f| f.pushes != 1).count();
    let checks = vec![
        Check {
            name: "Every fan is paid exactly once",
            passed: overpaid == 0 && unpaid == 0,
            found: format!("{overpaid} paid twice or more, {unpaid} not paid"),
        },
        Check {
            name: "The reward pool pays what it owes",
            passed: paid_out == REWARD * FANS as i64 && world.store.ledger_sum()? == 0,
            found: format!(
                "{paid_out} coins left the pool, {} owed",
                REWARD * FANS as i64
            ),
        },
        Check {
            name: "Feed and chat show the goal in time",
            passed: live.is_some_and(|ms| ms <= LIVE_BUDGET_MS),
            found: match live {
                Some(ms) => format!("visible after {ms} ms, budget {LIVE_BUDGET_MS} ms"),
                None => "never shown".to_string(),
            },
        },
        Check {
            name: "Each fan gets one notification",
            passed: noisy == 0,
            found: format!("{noisy} fans got none or more than one"),
        },
    ];
    Ok(Report {
        checks,
        fans,
        log: std::mem::take(&mut seen.log),
    })
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Backend {
    Inherited,
    Stabilized,
}

pub async fn run(backend: Backend, faults: Faults) -> Result<Report, Error> {
    let store = Store::new()?;
    let lose: HashSet<String> = if faults.lost_reply {
        ["fan-03", "fan-09", "fan-16"]
            .into_iter()
            .map(String::from)
            .collect()
    } else {
        HashSet::new()
    };
    let service = wallet::start(store.clone(), lose).await?;
    let world = World {
        started: Instant::now(),
        faults,
        store,
        seen: Arc::default(),
    };
    match backend {
        Backend::Inherited => run_inherited(&world, service.client.clone()).await,
        Backend::Stabilized => run_stabilized(&world, service.client.clone()).await?,
    }
    report(&world)
}
