use crate::live::{Problem, Run, Systems, AT_ONCE, MS_PER_HOUR};
use axum::body::Bytes;
use axum::extract::rejection::JsonRejection;
use axum::extract::{DefaultBodyLimit, Path, State};
use axum::http::{header, HeaderValue, StatusCode};
use axum::middleware::{self, Next};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use lossmap_core::check::check;
use lossmap_core::model::Loss;
use lossmap_core::report::{Design, Searcher};
use lossmap_core::sample;
use lossmap_core::spec::MAX_BYTES;
use serde::Deserialize;
use serde_json::{json, Value};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tokio::sync::Semaphore;
use tower_http::services::{ServeDir, ServeFile};

#[derive(Clone)]
struct App {
    systems: Systems,
    /// Searches use a whole core, so only two run at once.
    searches: Arc<Semaphore>,
}

struct Failed(StatusCode, Value);

impl IntoResponse for Failed {
    fn into_response(self) -> Response {
        (self.0, Json(self.1)).into_response()
    }
}

type Answer = Result<Json<Value>, Failed>;

fn cannot(message: impl Into<String>) -> Failed {
    Failed(StatusCode::UNPROCESSABLE_ENTITY, json!({ "error": message.into() }))
}

impl From<Problem> for Failed {
    fn from(p: Problem) -> Failed {
        match p {
            Problem::Busy(s) => Failed(StatusCode::CONFLICT, json!({ "error": format!("busy, free in {s} seconds at the latest"), "free_in": s })),
            Problem::Gone => Failed(StatusCode::NOT_FOUND, json!({ "error": "This system has ended. Start a new one.", "gone": true })),
            Problem::Other(e) => cannot(e),
        }
    }
}

impl App {
    async fn compute(&self, work: impl FnOnce() -> Result<Value, String> + Send + 'static) -> Answer {
        let turn = tokio::time::timeout(Duration::from_secs(10), self.searches.clone().acquire_owned()).await;
        let Ok(Ok(turn)) = turn else {
            return Err(Failed(StatusCode::CONFLICT, json!({ "error": "Many searches are running. Try again in a few seconds." })));
        };
        let start = Instant::now();
        let result = tokio::task::spawn_blocking(move || {
            let _turn = turn;
            work()
        });
        let mut value = result.await.map_err(|_| cannot("the search failed"))?.map_err(cannot)?;
        value["ms"] = json!(start.elapsed().as_millis() as u64);
        Ok(Json(value))
    }
}

fn design(name: &str) -> Result<Design, String> {
    match name {
        "deployed" => sample::deployed(),
        "fixed" => sample::fixed(),
        _ => Err(format!("no design named {name}")),
    }
}

fn report(d: &Design) -> Result<Value, String> {
    serde_json::to_value(d.report(2)?).map_err(|e| e.to_string())
}

async fn sample_report(State(app): State<App>, Path(name): Path<String>) -> Answer {
    app.compute(move || {
        let mut value = report(&design(&name)?)?;
        value["fix"] = json!(sample::FIX_DIFF);
        value["description"] = json!(sample::DESCRIPTION);
        Ok(value)
    })
    .await
}

/// The text is searched and forgotten: it is not written anywhere.
async fn describe(State(app): State<App>, body: Result<Bytes, axum::extract::rejection::BytesRejection>) -> Answer {
    let body = body.map_err(|_| Failed(StatusCode::PAYLOAD_TOO_LARGE, json!({ "error": "The file is larger than 100 KB." })))?;
    let text = String::from_utf8(body.to_vec()).map_err(|_| cannot("The file is not text."))?;
    app.compute(move || report(&Design::read(&text, None)?)).await
}

async fn changes() -> Json<Value> {
    Json(json!(sample::CHANGES))
}

async fn check_change(State(app): State<App>, Path(id): Path<String>) -> Answer {
    let change = sample::CHANGES.into_iter().find(|c| c.id == id).ok_or_else(|| Failed(StatusCode::NOT_FOUND, json!({ "error": "no such change" })))?;
    app.compute(move || {
        let head = Design::read(sample::DESCRIPTION, Some(change.plan))?;
        serde_json::to_value(check(&sample::fixed()?, &head, false)?).map_err(|e| e.to_string())
    })
    .await
}

#[derive(Deserialize)]
struct Start {
    design: String,
    #[serde(default)]
    stolen: Vec<String>,
    #[serde(default)]
    replaces: Option<String>,
}

/// Finds the attack and sends the thief. When the design leaves no attack with these keys, the one that
/// was found in the design as deployed is tried, so that the visitor sees where it is refused.
async fn start(State(app): State<App>, body: Result<Json<Start>, JsonRejection>) -> Answer {
    let Json(s) = body.map_err(|e| cannot(e.body_text()))?;
    if s.stolen.len() > 2 {
        return Err(cannot("The page runs attacks with one or two keys."));
    }
    let d = design(&s.design).map_err(cannot)?;
    let mut run = Run {
        design: s.design.clone(),
        stolen: s.stolen.clone(),
        found_in: s.design.clone(),
        computed: Loss::ZERO,
        outcome: None,
        told: Vec::new(),
        finished: false,
        problem: None,
    };
    if !s.stolen.is_empty() {
        let (asked, stolen, name) = (d.clone(), s.stolen.clone(), s.design.clone());
        let found = tokio::task::spawn_blocking(move || {
            let ids: Vec<&str> = stolen.iter().map(String::as_str).collect();
            if let Some(unknown) = ids.iter().find(|i| asked.unit(i).is_none()) {
                return Err(format!("no key named {unknown}"));
            }
            let outcome = asked.attack(&mut Searcher::default(), &ids)?;
            let computed = outcome.loss;
            if computed > Loss::ZERO {
                return Ok((computed, outcome, name));
            }
            let before = sample::deployed()?;
            let known: Vec<&str> = ids.into_iter().filter(|i| before.unit(i).is_some()).collect();
            Ok((computed, before.attack(&mut Searcher::default(), &known)?, "deployed".to_string()))
        });
        let (computed, outcome, found_in) = found.await.map_err(|_| cannot("the search failed"))?.map_err(cannot)?;
        if outcome.steps.is_empty() {
            return Err(cannot("The search found no attack with these keys, so there is nothing to run."));
        }
        (run.computed, run.outcome, run.found_in) = (computed, Some(outcome), found_in);
    }
    let id = app.systems.start(Arc::new(d), run, s.replaces.as_deref()).await?;
    Ok(Json(json!({ "id": id, "ms_per_hour": MS_PER_HOUR })))
}

async fn view(State(app): State<App>, Path(id): Path<String>) -> Answer {
    let view = app.systems.get(&id)?.view().await?;
    serde_json::to_value(view).map(Json).map_err(|e| cannot(e.to_string()))
}

async fn act(State(app): State<App>, Path((id, action)): Path<(String, String)>) -> Answer {
    Ok(Json(app.systems.get(&id)?.act(&action).await?))
}

async fn end(State(app): State<App>, Path(id): Path<String>) -> StatusCode {
    app.systems.end(&id).await;
    StatusCode::NO_CONTENT
}

async fn headers(request: axum::extract::Request, next: Next) -> Response {
    let mut response = next.run(request).await;
    let h = response.headers_mut();
    h.insert(header::X_CONTENT_TYPE_OPTIONS, HeaderValue::from_static("nosniff"));
    h.insert(header::CONTENT_SECURITY_POLICY, HeaderValue::from_static("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"));
    response
}

pub fn router(systems: Systems, pages: &std::path::Path) -> Router {
    let app = App { systems, searches: Arc::new(Semaphore::new(2)) };
    let api = Router::new()
        .route("/sample/{design}", get(sample_report))
        .route("/describe", post(describe).layer(DefaultBodyLimit::max(MAX_BYTES)))
        .route("/changes", get(changes))
        .route("/changes/{id}/check", post(check_change))
        .route("/live", post(start))
        .route("/live/{id}", get(view).delete(end))
        .route("/live/{id}/{action}", post(act))
        .route("/limits", get(|| async { Json(json!({ "systems_at_once": AT_ONCE })) }))
        .fallback(|| async { Failed(StatusCode::NOT_FOUND, json!({ "error": "no such address" })) })
        .layer(DefaultBodyLimit::max(MAX_BYTES))
        .with_state(app);
    Router::new()
        .route("/health", get(|| async { Json(json!({ "status": "ok" })) }))
        .nest("/api", api)
        .fallback_service(ServeDir::new(pages).fallback(ServeFile::new(pages.join("index.html"))))
        .layer(middleware::from_fn(headers))
}
