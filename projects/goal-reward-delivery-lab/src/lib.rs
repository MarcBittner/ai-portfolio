pub mod sim;
pub mod store;
pub mod wallet;

use std::sync::Arc;

use axum::extract::State;
use axum::http::StatusCode;
use axum::response::Html;
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::Serialize;
use tokio::sync::Semaphore;

const PAGE: &str = include_str!("../static/index.html");
const RUNS_AT_ONCE: usize = 4;

#[derive(Serialize)]
pub struct Comparison {
    pub faults: sim::Faults,
    pub inherited: sim::Report,
    pub stabilized: sim::Report,
}

async fn goal(
    State(slots): State<Arc<Semaphore>>,
    Json(faults): Json<sim::Faults>,
) -> Result<Json<Comparison>, (StatusCode, String)> {
    let _slot = slots.try_acquire().map_err(|_| {
        (
            StatusCode::TOO_MANY_REQUESTS,
            "Busy with other visitors. Try again in a few seconds.".to_string(),
        )
    })?;
    let fail = |error: Box<dyn std::error::Error + Send + Sync>| {
        (StatusCode::INTERNAL_SERVER_ERROR, error.to_string())
    };
    let inherited = sim::run(sim::Backend::Inherited, faults)
        .await
        .map_err(fail)?;
    let stabilized = sim::run(sim::Backend::Stabilized, faults)
        .await
        .map_err(fail)?;
    Ok(Json(Comparison {
        faults,
        inherited,
        stabilized,
    }))
}

pub fn app() -> Router {
    Router::new()
        .route("/", get(|| async { Html(PAGE) }))
        .route("/health", get(|| async { "ok" }))
        .route("/v1/goals", post(goal))
        .with_state(Arc::new(Semaphore::new(RUNS_AT_ONCE)))
}
