//! The program as a visitor meets it: real processes, a live clock (one hour is one second), real requests.
use serde_json::{json, Value};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

struct Server {
    process: Child,
    base: String,
    http: reqwest::Client,
}

impl Server {
    async fn start(live_seconds: u32) -> Server {
        Server::with(live_seconds, 20).await
    }

    async fn with(live_seconds: u32, unwatched_seconds: u32) -> Server {
        let port = std::net::TcpListener::bind("127.0.0.1:0").unwrap().local_addr().unwrap().port();
        let process = Command::new(env!("CARGO_BIN_EXE_lossmap-web"))
            .env("PORT", port.to_string())
            .env("LIVE_SECONDS", live_seconds.to_string())
            .env("UNWATCHED_SECONDS", unwatched_seconds.to_string())
            .stdout(Stdio::null())
            .spawn()
            .unwrap();
        let s = Server { process, base: format!("http://127.0.0.1:{port}"), http: reqwest::Client::new() };
        for _ in 0..200 {
            if s.http.get(format!("{}/health", s.base)).send().await.is_ok() {
                return s;
            }
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
        panic!("the server did not start");
    }

    async fn get(&self, path: &str) -> (u16, Value) {
        let r = self.http.get(format!("{}{path}", self.base)).send().await.unwrap();
        (r.status().as_u16(), r.json().await.unwrap_or(Value::Null))
    }

    async fn post(&self, path: &str, body: Value) -> (u16, Value) {
        let r = self.http.post(format!("{}{path}", self.base)).json(&body).send().await.unwrap();
        (r.status().as_u16(), r.json().await.unwrap_or(Value::Null))
    }

    async fn live(&self, design: &str, stolen: &[&str]) -> String {
        let (code, v) = self.post("/api/live", json!({ "design": design, "stolen": stolen })).await;
        assert_eq!(code, 200, "{v}");
        v["id"].as_str().unwrap().to_string()
    }

    async fn press(&self, id: &str, action: &str) -> Value {
        self.post(&format!("/api/live/{id}/{action}"), json!({})).await.1
    }

    async fn until(&self, id: &str, seconds: u64, what: &str, done: impl Fn(&Value) -> bool) -> Value {
        let start = Instant::now();
        loop {
            let (_, v) = self.get(&format!("/api/live/{id}")).await;
            if done(&v) {
                return v;
            }
            assert!(start.elapsed() < Duration::from_secs(seconds), "{what} did not happen: {v}");
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
    }
}

impl Drop for Server {
    fn drop(&mut self) {
        // Asked politely it ends its systems and removes their folders.
        Command::new("sh").args(["-c", &format!("kill -TERM {}", self.process.id())]).status().ok();
        self.process.wait().ok();
    }
}

fn minting(v: &Value) -> String {
    v["minting"].as_str().unwrap_or_default().to_string()
}

#[tokio::test]
async fn the_theft_loses_what_was_computed_and_the_fix_refuses_step_three() {
    let s = Server::start(300).await;
    let deployed = s.live("deployed", &["operations"]).await;
    let fixed = s.live("fixed", &["operations"]).await;

    let v = s.until(&fixed, 20, "the refusal", |v| v["run"]["finished"] == true).await;
    let told = v["run"]["told"].as_array().unwrap();
    assert_eq!(told.len(), 3);
    assert_eq!((&told[2]["n"], &told[2]["ok"]), (&json!(3), &json!(false)));
    assert!(told[2]["answer"].as_str().unwrap().contains("emergency-price-2"));
    assert_eq!((&v["run"]["computed"], &v["measured"]), (&json!(0), &json!(0)));

    let v = s.until(&deployed, 70, "the end of the theft", |v| v["run"]["finished"] == true).await;
    assert!(v["run"]["told"].as_array().unwrap().iter().all(|t| t["ok"] == true), "{v}");
    assert_eq!(v["run"]["computed"], json!(1_485_000));
    assert_eq!(v["measured"], v["run"]["computed"]);
    assert_eq!(v["without_a_bond"], v["run"]["computed"]);
    assert_eq!(v["pause_after"]["minutes"], json!(15));
}

#[tokio::test]
async fn silence_is_not_a_match_and_a_dead_watcher_stops_new_tokens() {
    let s = Server::start(300).await;
    let id = s.live("fixed", &[]).await;
    let press = |action: &'static str| s.press(&id, action);
    s.until(&id, 10, "an open ledger", |v| minting(v).starts_with("Open") && v["log_lines"].as_u64() > Some(6)).await;
    assert_eq!(press("mint").await["ok"], true);

    press("silence-custodian").await;
    let v = s.until(&id, 10, "the stop", |v| minting(v).starts_with("Stopped")).await;
    assert!(minting(&v).contains("Silence is not a match"), "{}", minting(&v));
    assert_eq!(press("mint").await["text"], "The custodian does not answer, so no bond can be deposited.");
    assert_eq!(press("start-custodian").await["ok"], true);
    s.until(&id, 10, "minting again", |v| minting(v).starts_with("Open")).await;
    assert_eq!(press("mint").await["ok"], true);

    press("kill-watcher").await;
    s.until(&id, 10, "the stop without a watcher", |v| minting(v).contains("last comparison is")).await;
    let refused = press("mint").await;
    assert_eq!(refused["ok"], false);
    assert!(refused["text"].as_str().unwrap().contains("the last comparison with the custodian is"));
    press("start-watcher").await;
    s.until(&id, 10, "minting again", |v| minting(v).starts_with("Open")).await;

    assert_eq!(press("check-log").await["ok"], true);
    let rewritten = press("rewrite-log").await;
    assert!(rewritten["text"].as_str().unwrap().contains("the log was rewritten"), "{rewritten}");
    let changed = press("change-log-line").await;
    let line = changed["text"].as_str().unwrap().split(' ').nth(1).unwrap().to_string();
    let found = press("check-log").await;
    assert_eq!(found["ok"], false);
    assert!(found["text"].as_str().unwrap().contains(&format!("line {line} was changed")), "{found}");
}

#[tokio::test]
async fn a_fifth_visitor_waits_and_places_come_back() {
    let s = Server::start(6).await;
    for _ in 0..4 {
        s.live("fixed", &[]).await;
    }
    let (code, v) = s.post("/api/live", json!({ "design": "fixed" })).await;
    assert_eq!(code, 409);
    assert!(v["error"].as_str().unwrap().starts_with("busy, free in") && v["error"].as_str().unwrap().ends_with("at the latest"), "{v}");
    assert_eq!(s.get("/api/sample/deployed").await.0, 200, "computing still works");
    tokio::time::sleep(Duration::from_secs(8)).await;
    let id = s.live("fixed", &[]).await;
    let (_, second) = s.post("/api/live", json!({ "design": "deployed", "replaces": id })).await;
    assert_eq!(s.get(&format!("/api/live/{id}")).await.0, 404, "one system for each visitor");
    assert!(second["id"].is_string());
}

#[tokio::test]
async fn a_system_that_nobody_watches_gives_its_place_to_the_next_visitor() {
    let s = Server::with(300, 2).await;
    let mut ids = Vec::new();
    for _ in 0..4 {
        ids.push(s.live("fixed", &[]).await);
    }
    for _ in 0..12 {
        for id in &ids[1..] {
            assert_eq!(s.get(&format!("/api/live/{id}")).await.0, 200);
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    s.live("fixed", &[]).await;
    let mut codes = Vec::new();
    for id in &ids {
        codes.push(s.get(&format!("/api/live/{id}")).await.0);
    }
    assert_eq!(codes, [404, 200, 200, 200], "only the one that nobody watched is ended");
}

#[tokio::test]
async fn what_a_visitor_sends_is_checked_here() {
    let s = Server::start(300).await;
    let send = |body: Vec<u8>| s.http.post(format!("{}/api/describe", s.base)).body(body).send();
    assert_eq!(send(vec![b'#'; 100 * 1024 + 1]).await.unwrap().status(), 413);
    assert_eq!(send(vec![0xff, 0xfe]).await.unwrap().status(), 422);
    assert_eq!(send(b"[promise".to_vec()).await.unwrap().status(), 422);
    let r = send(lossmap_core::sample::DESCRIPTION.into()).await.unwrap();
    assert_eq!(r.status(), 200);
    assert_eq!(r.json::<Value>().await.unwrap()["needs"], 2);
    assert_eq!(s.post("/api/live", json!({ "design": "../x" })).await.0, 422);
    assert_eq!(s.post("/api/live", json!({ "design": "fixed", "stolen": ["../../etc"] })).await.0, 422);
    assert_eq!(s.post("/api/live", json!([1])).await.0, 422);
    assert_eq!(s.get("/api/live/none").await.0, 404);
    assert_eq!(s.get("/api/nothing").await.0, 404);
}
