use crate::model::{parse, ModelError};
use crate::plan::Decisions;
use crate::rollout::{abandon, resume, start, Fault};
use crate::workspace::{Workspace, Workspaces};
use axum::extract::{DefaultBodyLimit, FromRequestParts, State};
use axum::http::request::Parts;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::Deserialize;
use serde_json::{json, Value};
use std::path::Path;
use std::sync::Arc;
use tower_http::services::{ServeDir, ServeFile};

pub struct Problem(StatusCode, Value);

impl IntoResponse for Problem {
    fn into_response(self) -> Response {
        (self.0, Json(self.1)).into_response()
    }
}

impl From<ModelError> for Problem {
    fn from(e: ModelError) -> Self {
        Problem(StatusCode::UNPROCESSABLE_ENTITY, json!({ "error": e.message, "line": e.line }))
    }
}

fn conflict(e: String) -> Problem {
    Problem(StatusCode::CONFLICT, json!({ "error": e }))
}

fn invalid(e: String) -> Problem {
    Problem(StatusCode::UNPROCESSABLE_ENTITY, json!({ "error": e }))
}

type Shared = Arc<Workspaces>;
type Reply = Result<Json<Value>, Problem>;

/// The visitor's own table, by the id their browser made up.
struct Visitor(String);

impl<S: Send + Sync> FromRequestParts<S> for Visitor {
    type Rejection = Problem;
    async fn from_request_parts(parts: &mut Parts, _: &S) -> Result<Self, Problem> {
        let id = parts.headers.get("x-workspace").and_then(|v| v.to_str().ok()).unwrap_or("");
        if (16..=32).contains(&id.len()) && id.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) {
            return Ok(Visitor(id.into()));
        }
        Err(invalid("send an X-Workspace header of 16 to 32 hex digits".into()))
    }
}

#[derive(Deserialize)]
struct PlanBody {
    model: String,
    #[serde(default)]
    decisions: Decisions,
}

#[derive(Deserialize)]
struct RolloutBody {
    model: String,
    #[serde(default)]
    decisions: Decisions,
    #[serde(default = "no_fault")]
    fault: Fault,
}

#[derive(Deserialize)]
struct DeployBody {
    model: String,
}

fn no_fault() -> Fault {
    Fault::None
}

async fn open(all: &Shared, v: &Visitor) -> Result<Arc<Workspace>, Problem> {
    all.get(&v.0).await.map_err(conflict)
}

async fn health(State(all): State<Shared>) -> Json<Value> {
    Json(json!({ "status": "ok", "database": if all.server.ch.is_up() { "up" } else { "starting" } }))
}

async fn state(State(all): State<Shared>, v: Visitor) -> Reply {
    Ok(Json(open(&all, &v).await?.state().await))
}

async fn plan(State(all): State<Shared>, v: Visitor, Json(b): Json<PlanBody>) -> Reply {
    let to = parse(&b.model)?;
    let ws = open(&all, &v).await?;
    let (plan, facts, version) = ws.plan(&to, &b.decisions).await.map_err(invalid)?;
    Ok(Json(json!({ "plan": plan, "facts": facts, "version": version })))
}

async fn rollout(State(all): State<Shared>, v: Visitor, Json(b): Json<RolloutBody>) -> Reply {
    parse(&b.model)?;
    let ws = open(&all, &v).await?;
    let run = start(&ws, &b.model, b.decisions, b.fault).await.map_err(conflict)?;
    Ok(Json(json!({ "id": run.id })))
}

async fn resume_run(State(all): State<Shared>, v: Visitor) -> Reply {
    resume(&open(&all, &v).await?).await.map_err(conflict)?;
    Ok(Json(json!({ "ok": true })))
}

async fn abandon_run(State(all): State<Shared>, v: Visitor) -> Reply {
    abandon(&open(&all, &v).await?).await.map_err(conflict)?;
    Ok(Json(json!({ "ok": true })))
}

async fn set_aside(State(all): State<Shared>, v: Visitor) -> Reply {
    let rows = open(&all, &v).await?.set_aside_rows().await.map_err(|e| conflict(e.to_string()))?;
    Ok(Json(json!({ "set_aside": rows })))
}

/// Starts over from the reader's own model, with invented rows in it.
async fn deploy(State(all): State<Shared>, v: Visitor, Json(b): Json<DeployBody>) -> Reply {
    parse(&b.model)?;
    all.replace(&v.0, Some(&b.model)).await.map_err(invalid)?;
    Ok(Json(json!({ "ok": true })))
}

async fn reset(State(all): State<Shared>, v: Visitor) -> Reply {
    all.replace(&v.0, None).await.map_err(conflict)?;
    Ok(Json(json!({ "ok": true })))
}

pub fn router(all: Shared, dist: &Path) -> Router {
    Router::new()
        .route("/health", get(health))
        .route("/api/state", get(state))
        .route("/api/plan", post(plan))
        .route("/api/rollout", post(rollout))
        .route("/api/rollout/resume", post(resume_run))
        .route("/api/rollout/abandon", post(abandon_run))
        .route("/api/set-aside", get(set_aside))
        .route("/api/deploy", post(deploy))
        .route("/api/reset", post(reset))
        .layer(DefaultBodyLimit::max(64 * 1024))
        .with_state(all)
        .fallback_service(ServeDir::new(dist).not_found_service(ServeFile::new(dist.join("index.html"))))
}
