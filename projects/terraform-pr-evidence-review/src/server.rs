//! HTTP API and the single static page.

use std::collections::{HashMap, VecDeque};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use axum::extract::{DefaultBodyLimit, Path, State};
use axum::http::{HeaderMap, StatusCode};
use axum::response::{Html, IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use serde_json::{json, Value};

use crate::evaluate::run_eval;
use crate::llm;
use crate::narrate;
use crate::review::{self, s, Review};
use crate::samples;

const MAX_REVIEWS: usize = 60;
const MAX_BODY: usize = 300_000;

#[derive(Default)]
pub struct Store {
    reviews: HashMap<String, Review>,
    order: VecDeque<String>,
}

pub struct AppState {
    pub store: Mutex<Store>,
}

impl AppState {
    pub fn new() -> Self {
        AppState { store: Mutex::new(Store::default()) }
    }
}

static COUNTER: AtomicU64 = AtomicU64::new(0);

fn new_id() -> String {
    let n = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos() as u64)
        .unwrap_or(0);
    let c = COUNTER.fetch_add(1, Ordering::Relaxed);
    let h = format!("{:x}", n ^ c.wrapping_mul(0x9e37_79b9_7f4a_7c15));
    let tail: String = h.chars().rev().take(10).collect();
    tail.chars().rev().collect()
}

fn keep(state: &Arc<AppState>, rev: Review) -> Value {
    let view = review::view(&rev);
    let mut st = state.store.lock().unwrap();
    st.order.push_back(rev.id.clone());
    st.reviews.insert(rev.id.clone(), rev);
    while st.order.len() > MAX_REVIEWS {
        if let Some(old) = st.order.pop_front() {
            st.reviews.remove(&old);
        }
    }
    view
}

fn err(code: StatusCode, detail: impl Into<String>) -> Response {
    (code, Json(json!({"detail": detail.into()}))).into_response()
}

pub async fn health() -> Json<Value> {
    Json(json!({"status": "ok", "version": env!("CARGO_PKG_VERSION"), "gateway": llm::configured()}))
}

pub async fn index() -> Html<&'static str> {
    Html(include_str!("../static/index.html"))
}

pub async fn scenarios() -> Json<Value> {
    let list: Vec<Value> = samples::SCENARIOS
        .iter()
        .map(|(id, _, title, blurb)| {
            json!({"id": id, "title": title, "blurb": blurb, "guided": samples::GUIDED.contains(id)})
        })
        .collect();
    Json(json!({"scenarios": list}))
}

pub async fn scenario_input(Path(scenario): Path<String>) -> Response {
    match samples::generate(&scenario, 0) {
        Ok((plan, live)) => Json(json!({"plan": plan, "live": live})).into_response(),
        Err(_) => err(StatusCode::NOT_FOUND, "no such scenario"),
    }
}

pub async fn create_review(State(state): State<Arc<AppState>>, Json(body): Json<Value>) -> Response {
    let scenario = body.get("scenario").and_then(Value::as_str).unwrap_or("");
    let Some((_, title, _)) = samples::scenario(scenario) else {
        let names: Vec<&str> = samples::SCENARIOS.iter().map(|x| x.0).collect();
        return err(StatusCode::UNPROCESSABLE_ENTITY, format!("scenario must be one of {}", names.join(", ")));
    };
    let seed = match body.get("seed") {
        None | Some(Value::Null) => 0,
        Some(v) => match v.as_u64() {
            Some(n) if n <= 2 => n as usize,
            _ => return err(StatusCode::UNPROCESSABLE_ENTITY, "seed must be between 0 and 2"),
        },
    };
    let (plan, live) = match samples::generate(scenario, seed) {
        Ok(p) => p,
        Err(e) => return err(StatusCode::UNPROCESSABLE_ENTITY, e),
    };
    match review::review(&plan, Some(&live), &new_id(), title) {
        Ok(rev) => Json(keep(&state, rev)).into_response(),
        Err(e) => err(StatusCode::UNPROCESSABLE_ENTITY, e),
    }
}

pub async fn review_plan(State(state): State<Arc<AppState>>, Json(body): Json<Value>) -> Response {
    let plan = body.get("plan").cloned().unwrap_or(Value::Null);
    let live = body.get("live").cloned().filter(|v| !v.is_null());
    match review::review(&plan, live.as_ref(), &new_id(), "Pasted plan") {
        Ok(rev) => Json(keep(&state, rev)).into_response(),
        Err(e) => {
            let msg: String = e.chars().take(160).collect();
            err(StatusCode::UNPROCESSABLE_ENTITY, format!("could not read that plan: {msg}"))
        }
    }
}

pub async fn narrate_review(State(state): State<Arc<AppState>>, Path(id): Path<String>, headers: HeaderMap) -> Response {
    let rev = {
        let st = state.store.lock().unwrap();
        st.reviews.get(&id).cloned()
    };
    let Some(rev) = rev else { return err(StatusCode::NOT_FOUND, "no such review") };
    let narration = if let Some(n) = &rev.narration {
        n.clone()
    } else {
        let visitor = headers
            .get("x-forwarded-for")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
            .split(',')
            .next()
            .unwrap_or("")
            .trim()
            .to_string();
        let rev2 = rev.clone();
        let n = match tokio::task::spawn_blocking(move || narrate::narrate(&rev2, &visitor)).await {
            Ok(n) => n,
            Err(_) => return err(StatusCode::INTERNAL_SERVER_ERROR, "narration failed"),
        };
        let mut st = state.store.lock().unwrap();
        if let Some(r) = st.reviews.get_mut(&id) {
            if r.narration.is_none() {
                r.narration = Some(n.clone());
                r.audit.add("reviewer", "comment_written", json!({"source": n.source, "tier": n.tier}));
            }
            r.narration.clone().unwrap_or(n)
        } else {
            n
        }
    };
    Json(json!({"narration": {"text": narration.text, "source": narration.source, "tier": narration.tier, "label": narration.label}})).into_response()
}

pub async fn approve(State(state): State<Arc<AppState>>, Path(id): Path<String>, Json(body): Json<Value>) -> Response {
    let approver = body.get("approver").and_then(Value::as_str).map(str::trim).unwrap_or("").to_string();
    let n = approver.chars().count();
    if !(2..=60).contains(&n) {
        return err(StatusCode::UNPROCESSABLE_ENTITY, "approver must be 2 to 60 characters");
    }
    let mut st = state.store.lock().unwrap();
    let Some(rev) = st.reviews.get_mut(&id) else { return err(StatusCode::NOT_FOUND, "no such review") };
    match rev.action_status.as_str() {
        "blocked" => {
            return err(StatusCode::CONFLICT, "a critical finding cannot be approved: change the Terraform, then review again")
        }
        "waiting_for_access" => {
            return err(StatusCode::CONFLICT, "nobody can approve what was not read: grant the missing access, then review again")
        }
        "awaiting_approval" => {}
        other => return err(StatusCode::CONFLICT, format!("nothing to approve ({})", other.replace('_', " "))),
    }
    rev.action_status = "approved".to_string();
    let caps: Vec<String> = rev.findings.iter().map(|f| s(&f["capability"]).to_string()).collect();
    rev.audit.add(&approver, "approved", json!({"findings": caps}));
    Json(review::view(rev)).into_response()
}

pub async fn evaluation() -> Json<Value> {
    Json(run_eval())
}

pub fn app(state: Arc<AppState>) -> Router {
    Router::new()
        .route("/", get(index))
        .route("/health", get(health))
        .route("/api/scenarios", get(scenarios))
        .route("/api/scenarios/:scenario/input", get(scenario_input))
        .route("/api/reviews", post(create_review))
        .route("/api/reviews/plan", post(review_plan))
        .route("/api/reviews/:id/narrate", post(narrate_review))
        .route("/api/reviews/:id/approve", post(approve))
        .route("/api/eval", get(evaluation))
        .layer(DefaultBodyLimit::max(MAX_BODY))
        .with_state(state)
}
