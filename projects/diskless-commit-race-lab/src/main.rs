use axum::extract::{DefaultBodyLimit, Path, State};
use axum::http::{HeaderValue, StatusCode, header};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router, middleware};
use racelab::commit::Rules;
use racelab::explore::{self, Found, MOST_STATES, Setup, Walk};
use racelab::store::{Store, Weather};
use racelab::{engine, inspect, load};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::HashMap;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tokio::net::TcpListener;
use tokio::sync::Semaphore;
use tokio::time::timeout;

struct App {
    found: Mutex<HashMap<(Rules, Setup), Found>>,
    searching: Semaphore,
    running: Semaphore,
}

struct Problem(StatusCode, String);

impl IntoResponse for Problem {
    fn into_response(self) -> Response {
        (self.0, Json(json!({ "problem": self.1 }))).into_response()
    }
}

fn wrong(text: impl Into<String>) -> Problem {
    Problem(StatusCode::UNPROCESSABLE_ENTITY, text.into())
}
fn busy() -> Problem {
    Problem(
        StatusCode::CONFLICT,
        "Other visitors are using the machine right now. Try again in a moment.".into(),
    )
}
fn broke(e: impl std::fmt::Display) -> Problem {
    Problem(StatusCode::FAILED_DEPENDENCY, format!("The run stopped early: {e}."))
}

/// Reads the body here, so that a wrong one gets an answer in the same form as other problems.
fn read<T: for<'a> Deserialize<'a>>(body: &str) -> Result<T, Problem> {
    serde_json::from_str(body).map_err(|e| wrong(format!("This request cannot be read: {e}.")))
}

#[derive(Deserialize)]
struct Ask {
    rules: Rules,
    setup: Setup,
    #[serde(default)]
    steps: Vec<String>,
}

impl Ask {
    fn checked(body: &str) -> Result<Ask, Problem> {
        let a: Ask = read(body)?;
        match a.setup.problem() {
            Some(p) => Err(wrong(p)),
            None if a.steps.len() > 200 => Err(wrong("At most 200 steps.")),
            None => Ok(a),
        }
    }
}

#[derive(Serialize)]
struct Answer {
    #[serde(flatten)]
    found: Found,
    cure: Vec<&'static str>,
    walk: Walk,
}

async fn search(app: &App, rules: Rules, setup: Setup) -> Result<Found, Problem> {
    let key = (rules, setup);
    let known = || app.found.lock().unwrap().get(&key).cloned();
    if let Some(f) = known() {
        return Ok(f);
    }
    let _turn = timeout(Duration::from_secs(25), app.searching.acquire())
        .await
        .map_err(|_| busy())?
        .map_err(broke)?;
    if let Some(f) = known() {
        return Ok(f);
    }
    let f = tokio::task::spawn_blocking(move || explore::search(rules, setup, MOST_STATES))
        .await
        .map_err(broke)?;
    app.found.lock().unwrap().insert(key, f.clone());
    Ok(f)
}

async fn explore(State(app): State<Arc<App>>, body: String) -> Result<Json<Answer>, Problem> {
    let a = Ask::checked(&body)?;
    let found = search(&app, a.rules, a.setup).await?;
    let cure = if found.fault.is_some() {
        explore::cure(a.rules, a.setup, &found.steps)
    } else {
        vec![]
    };
    let walk = explore::walk(a.rules, a.setup, &found.steps);
    Ok(Json(Answer { found, cure, walk }))
}

async fn walk(body: String) -> Result<Json<Walk>, Problem> {
    let a = Ask::checked(&body)?;
    Ok(Json(explore::walk(a.rules, a.setup, &a.steps)))
}

#[derive(Deserialize)]
struct RunAsk {
    rules: Rules,
}

async fn run(State(app): State<Arc<App>>, body: String) -> Result<Json<load::Report>, Problem> {
    let a: RunAsk = read(&body)?;
    let _turn = timeout(Duration::from_secs(25), app.running.acquire())
        .await
        .map_err(|_| busy())?
        .map_err(broke)?;
    let seed = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_nanos() as u64);
    let report = timeout(Duration::from_secs(40), load::run(a.rules, seed))
        .await
        .map_err(|_| broke("it took too long"))?;
    report.map(Json).map_err(broke)
}

#[derive(Deserialize)]
struct Bytes {
    hex: String,
}

async fn wire(body: String) -> Result<Json<inspect::Told>, Problem> {
    let b: Bytes = read(&body)?;
    let raw = inspect::parse_hex(&b.hex).map_err(wrong)?;
    Ok(Json(inspect::explain(raw).await))
}

async fn example(Path(kind): Path<String>) -> Result<Json<serde_json::Value>, Problem> {
    let hex = inspect::example(&kind).ok_or(Problem(StatusCode::NOT_FOUND, "There is no such example.".into()))?;
    Ok(Json(json!({ "hex": hex })))
}

fn file(kind: &'static str, text: &'static str) -> impl IntoResponse {
    ([(header::CONTENT_TYPE, kind)], text)
}

async fn guard(req: axum::extract::Request, next: middleware::Next) -> Response {
    let mut res = next.run(req).await;
    let h = res.headers_mut();
    h.insert(header::CACHE_CONTROL, HeaderValue::from_static("private, no-store"));
    h.insert(header::X_CONTENT_TYPE_OPTIONS, HeaderValue::from_static("nosniff"));
    h.insert(
        header::CONTENT_SECURITY_POLICY,
        HeaderValue::from_static("default-src 'self'; img-src 'self' data:; style-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
    );
    res
}

/// Engines for a Kafka client of your own, for example `KAFKA_PORTS=9092,9093`. Off unless asked for.
async fn open_engines(ports: &str) -> Result<Vec<engine::Running>, Box<dyn std::error::Error>> {
    let ports: Vec<u16> = ports.split(',').map(|p| p.trim().parse()).collect::<Result<_, _>>()?;
    let usual = Duration::from_millis(5);
    let store = Store::new(Weather { usual, ..Weather::CALM }, 1);
    let mut all = vec![];
    for (i, p) in ports.iter().enumerate() {
        let l = TcpListener::bind(("0.0.0.0", *p)).await?;
        all.push(engine::start(i as u8, l, ports.clone(), store.clone(), Rules::ALL));
    }
    println!("engines listen on {ports:?}, topic {}", engine::TOPIC);
    Ok(all)
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let app = Arc::new(App {
        found: Mutex::default(),
        searching: Semaphore::new(1),
        running: Semaphore::new(1),
    });
    let _open = match std::env::var("KAFKA_PORTS") {
        Ok(p) => open_engines(&p).await?,
        Err(_) => vec![],
    };
    let routes = Router::new()
        .route("/", get(async || file("text/html; charset=utf-8", include_str!("../static/index.html"))))
        .route(
            "/app.js",
            get(async || file("text/javascript; charset=utf-8", include_str!("../static/app.js"))),
        )
        .route("/app.css", get(async || file("text/css; charset=utf-8", include_str!("../static/app.css"))))
        .route("/health", get(async || Json(json!({ "status": "ok" }))))
        .route("/api/explore", post(explore))
        .route("/api/walk", post(walk))
        .route("/api/run", post(run))
        .route("/api/wire", post(wire))
        .route("/api/example/{kind}", get(example))
        .fallback(async || {
            let page = "<!doctype html><meta name=viewport content=\"width=device-width\"><title>No such page</title><p>There is no such page. <a href=\"/\">Find the race</a></p>";
            (StatusCode::NOT_FOUND, file("text/html; charset=utf-8", page))
        })
        .layer(DefaultBodyLimit::max(400 << 10))
        .layer(middleware::from_fn(guard))
        .with_state(app);
    let port: u16 = std::env::var("PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8080);
    let listener = TcpListener::bind(("0.0.0.0", port)).await?;
    println!("listening on {port}");
    let stop = async {
        let mut term = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()).expect("a signal handler");
        tokio::select! { _ = term.recv() => {}, _ = tokio::signal::ctrl_c() => {} }
    };
    axum::serve(listener, routes).with_graceful_shutdown(stop).await?;
    Ok(())
}
