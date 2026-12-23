//! Control endpoints for the console: fleet state, fault injection, control tick, load and batch jobs.
use crate::{
    fleet::{self, Fault, Fleet},
    gateway::{read_body, respond},
    App,
};
use pingora::{proxy::Session, Result};
use serde::Serialize;
use serde_json::{json, Value};
use std::sync::Arc;

const PAGE: &str = include_str!("../static/index.html");

#[derive(Default, Clone, Serialize)]
pub struct Batch {
    pub total: u32,
    pub done: u32,
    pub failed: u32,
}

pub fn state(app: &App) -> Value {
    let lines = app.meter.lines();
    let billed: u64 = lines.iter().map(|l| l.delivered_tokens).sum();
    let micro: u64 = lines.iter().map(|l| l.micro_usd).sum();
    let f = app.fleet();
    let generated: u64 = f.nodes.iter().map(|n| n.generated_tokens).sum();
    let nodes: Vec<Value> = f
        .nodes
        .iter()
        .map(|n| {
            let mut v = serde_json::to_value(n).unwrap_or_default();
            v["tok_per_s"] = json!(n.measured_tok_per_s().round());
            v["success"] = json!((n.success_rate() * 100.0).round());
            v["mtok_per_usd"] = json!((n.throughput_per_dollar() / 1e4).round() / 100.0);
            v
        })
        .collect();
    let batch = app.batch.lock().unwrap_or_else(|e| e.into_inner()).clone();
    json!({
        "nodes": nodes,
        "events": f.events,
        "batch": batch,
        "totals": {"requests": lines.len(), "generated_tokens": generated, "billed_tokens": billed, "micro_usd": micro},
        "ledger": lines.iter().take(12).collect::<Vec<_>>(),
    })
}

/// Sends real requests back through the proxy, so load takes the same path as any caller.
fn send(app: &Arc<App>, client: reqwest::Client, k: u32, batch: bool) -> impl std::future::Future<Output = u16> {
    let url = format!("http://127.0.0.1:{}/v1/chat/completions", app.port);
    let model = if k.is_multiple_of(3) { fleet::CHAT2 } else { fleet::CHAT };
    let customer = ["acme-notes", "kite-search", "orbit-chat"][k as usize % 3];
    let body = json!({"model": model, "max_tokens": 24, "stream": true,
        "messages": [{"role": "user", "content": "summarise this support ticket in two lines"}]});
    async move {
        let mut req = client.post(url).header("x-customer", customer).json(&body);
        if batch {
            req = req.header("x-priority", "batch");
        }
        match req.send().await {
            Ok(r) => {
                let status = r.status().as_u16();
                match r.bytes().await {
                    Ok(_) => status,
                    Err(_) => 0,
                }
            }
            Err(_) => 0,
        }
    }
}

async fn traffic(app: Arc<App>, count: u32) -> Value {
    let client = reqwest::Client::new();
    let mut tasks = tokio::task::JoinSet::new();
    for k in 0..count {
        let f = send(&app, client.clone(), k, false);
        tasks.spawn(async move {
            tokio::time::sleep(std::time::Duration::from_millis(u64::from(k) * 40)).await;
            f.await
        });
    }
    let (mut ok, mut shed, mut failed) = (0, 0, 0);
    while let Some(r) = tasks.join_next().await {
        match r {
            Ok(200) => ok += 1,
            Ok(429) => shed += 1,
            _ => failed += 1,
        }
    }
    json!({"sent": count, "completed": ok, "shed_429": shed, "failed_or_cut_off": failed})
}

fn start_batch(app: Arc<App>, control: &tokio::runtime::Handle, count: u32) -> bool {
    {
        let mut b = app.batch.lock().unwrap_or_else(|e| e.into_inner());
        if b.done + b.failed < b.total {
            return false;
        }
        *b = crate::api::Batch {
            total: count,
            done: 0,
            failed: 0,
        };
    }
    control.spawn(async move {
        let client = reqwest::Client::new();
        let gate = Arc::new(tokio::sync::Semaphore::new(4));
        for k in 0..count {
            let Ok(permit) = gate.clone().acquire_owned().await else { break };
            let f = send(&app, client.clone(), k, true);
            let app = app.clone();
            tokio::spawn(async move {
                let status = f.await;
                let mut b = app.batch.lock().unwrap_or_else(|e| e.into_inner());
                if status == 200 {
                    b.done += 1;
                } else {
                    b.failed += 1;
                }
                drop(permit);
            });
        }
    });
    true
}

pub async fn handle(app: &Arc<App>, control: &tokio::runtime::Handle, session: &mut Session, path: &str) -> Result<bool> {
    const JSON: &str = "application/json";
    let post = session.req_header().method == http::Method::POST;
    match (post, path) {
        (false, "/") => respond(session, 200, "text/html; charset=utf-8", PAGE, &[]).await,
        (false, "/health") => respond(session, 200, JSON, r#"{"ok":true}"#, &[]).await,
        (false, "/api/state") => respond(session, 200, JSON, state(app).to_string(), &[]).await,
        (true, "/api/reset") => {
            *app.fleet() = Fleet::sample();
            app.meter.reset();
            *app.batch.lock().unwrap_or_else(|e| e.into_inner()) = Batch::default();
            respond(session, 200, JSON, state(app).to_string(), &[]).await
        }
        (true, "/api/tick") => {
            let out = app.fleet().tick();
            respond(session, 200, JSON, json!({ "changes": out }).to_string(), &[]).await
        }
        (true, "/api/fault") => {
            let v: Value = serde_json::from_slice(&read_body(session).await?).unwrap_or_default();
            let fault = v["fault"].as_str().and_then(Fault::parse);
            let found = {
                let mut f = app.fleet();
                let i = f.nodes.iter().position(|n| Some(n.name) == v["node"].as_str());
                match (i, fault) {
                    (Some(i), Some(fault)) => {
                        f.nodes[i].fault = fault;
                        true
                    }
                    _ => false,
                }
            };
            if found {
                respond(session, 200, JSON, r#"{"ok":true}"#, &[]).await
            } else {
                respond(session, 422, JSON, r#"{"error":"unknown node or fault"}"#, &[]).await
            }
        }
        (true, "/api/traffic") => {
            // Runs on the control runtime so the proxy's workers stay free to serve it.
            match control.spawn(traffic(app.clone(), 40)).await {
                Ok(v) => respond(session, 200, JSON, v.to_string(), &[]).await,
                Err(_) => respond(session, 500, JSON, r#"{"error":"load run failed"}"#, &[]).await,
            }
        }
        (true, "/api/batch") => {
            if start_batch(app.clone(), control, 60) {
                respond(session, 202, JSON, r#"{"queued":60}"#, &[]).await
            } else {
                respond(session, 409, JSON, r#"{"error":"a batch is already running"}"#, &[]).await
            }
        }
        _ => respond(session, 404, JSON, r#"{"error":"not found"}"#, &[]).await,
    }
}
