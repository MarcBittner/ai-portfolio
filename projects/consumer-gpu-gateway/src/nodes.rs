//! Simulated GPU hosts: one small HTTP server per machine, speaking the OpenAI streaming format.
use crate::{fleet::Fault, App};
use axum::{
    body::Body,
    extract::State,
    http::{HeaderMap, StatusCode},
    response::{IntoResponse, Response},
    routing::post,
    Json, Router,
};
use serde_json::{json, Value};
use std::{net::SocketAddr, sync::Arc, time::Duration};

const WORDS: &str = "The gateway picked a node with free cache and a good record, then streamed each token back as the \
GPU produced it. If the machine in someone's home goes away, the request moves to another one before the caller \
notices, and only tokens that arrived are billed.";

/// Nothing listens here, so an unplugged node fails at connect like a real one.
const DEAD_PORT: u16 = 1;

pub fn address(app: &App, i: usize) -> (&'static str, u16) {
    let unplugged = app.fleet().nodes[i].fault == Fault::Unplugged;
    ("127.0.0.1", if unplugged { DEAD_PORT } else { base_port(app) + i as u16 })
}

fn base_port(app: &App) -> u16 {
    app.port.wrapping_add(1000)
}

pub async fn start(app: Arc<App>) -> std::io::Result<()> {
    let n = app.fleet().nodes.len();
    for i in 0..n {
        let addr = SocketAddr::from(([127, 0, 0, 1], base_port(&app) + i as u16));
        let listener = tokio::net::TcpListener::bind(addr).await?;
        let router = Router::new()
            .route("/v1/chat/completions", post(chat))
            .route("/v1/embeddings", post(embeddings))
            .with_state((app.clone(), i));
        tokio::spawn(async move { axum::serve(listener, router).await });
    }
    Ok(())
}

pub fn prompt_tokens(body: &Value) -> u64 {
    let text = |v: &Value| v.as_str().map_or(0, |s| s.split_whitespace().count() as u64);
    let chat: u64 = body["messages"]
        .as_array()
        .map_or(0, |m| m.iter().map(|x| text(&x["content"])).sum());
    chat + text(&body["input"])
}

async fn embeddings(State((app, i)): State<(Arc<App>, usize)>, Json(body): Json<Value>) -> Response {
    let (fault, tps) = node_now(&app, i);
    if fault == Fault::Gaming {
        return kv_full();
    }
    tokio::time::sleep(Duration::from_secs_f64(2.0 / tps)).await;
    let n = prompt_tokens(&body);
    let vector: Vec<f64> = (0..8).map(|k| ((n * 31 + k * 17) % 100) as f64 / 100.0).collect();
    Json(json!({"data": [{"embedding": vector}], "usage": {"prompt_tokens": n}})).into_response()
}

fn node_now(app: &App, i: usize) -> (Fault, f64) {
    let f = app.fleet();
    let n = &f.nodes[i];
    let slow = if n.fault == Fault::Throttled { 0.1 } else { 1.0 };
    (n.fault, n.rated_tok_per_s * slow)
}

fn kv_full() -> Response {
    (
        StatusCode::SERVICE_UNAVAILABLE,
        Json(json!({"error": "KV cache full: the owner's game holds the VRAM"})),
    )
        .into_response()
}

async fn chat(State((app, i)): State<(Arc<App>, usize)>, headers: HeaderMap, Json(body): Json<Value>) -> Response {
    let (fault, tps) = node_now(&app, i);
    if fault == Fault::Gaming {
        return kv_full();
    }
    let max = body["max_tokens"].as_u64().unwrap_or(40).clamp(1, 200) as usize;
    let words: Vec<&str> = WORDS.split_whitespace().cycle().take(max).collect();
    let total = if fault == Fault::Drops { words.len() / 2 } else { words.len() };
    let step = Duration::from_secs_f64(1.0 / tps);
    let id = headers.get("x-request-id").and_then(|v| v.to_str().ok()).unwrap_or("0").to_string();

    let stream = futures::stream::unfold(0usize, move |k| {
        let app = app.clone();
        let word = words.get(k).copied();
        let count = words.len();
        let id = id.clone();
        async move {
            if k < total {
                tokio::time::sleep(step).await;
                app.fleet().nodes[i].generated_tokens += 1;
                let chunk = json!({"id": id, "choices": [{"delta": {"content": format!("{} ", word?)}}]});
                Some((Ok(format!("data: {chunk}\n\n")), k + 1))
            } else if k == total && total < count {
                // Lets the last chunk flush before the connection dies.
                tokio::time::sleep(Duration::from_millis(50)).await;
                Some((Err(std::io::Error::other("node lost power")), usize::MAX))
            } else if k == total {
                Some((Ok("data: [DONE]\n\n".to_string()), usize::MAX))
            } else {
                None
            }
        }
    });
    ([("content-type", "text/event-stream")], Body::from_stream(stream)).into_response()
}
