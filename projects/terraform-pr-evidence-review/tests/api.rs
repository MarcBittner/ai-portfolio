use std::io::{Read, Write};
use std::net::TcpStream;
use std::sync::Arc;

use serde_json::Value;

use pr_evidence::server::{app, AppState};

fn start() -> String {
    let state = Arc::new(AppState::new());
    let router = app(state);
    let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("bind");
    let addr = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    std::thread::spawn(move || {
        let rt = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
        rt.block_on(async move {
            let l = tokio::net::TcpListener::from_std(listener).expect("listener");
            let _ = axum::serve(l, router).await;
        });
    });
    format!("{addr}")
}

fn http(addr: &str, method: &str, path: &str, body: Option<&Value>) -> (u16, String) {
    let payload = body.map(|b| b.to_string()).unwrap_or_default();
    let mut s = TcpStream::connect(addr).expect("connect");
    let req = format!(
        "{method} {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{payload}",
        payload.len()
    );
    s.write_all(req.as_bytes()).expect("write");
    let mut resp = String::new();
    s.read_to_string(&mut resp).expect("read");
    let code = resp
        .lines()
        .next()
        .and_then(|l| l.split_whitespace().nth(1))
        .and_then(|c| c.parse().ok())
        .unwrap_or(0);
    let body = resp.split("\r\n\r\n").nth(1).unwrap_or("").to_string();
    (code, body)
}

fn json_body(body: &str) -> Value {
    serde_json::from_str(body).unwrap_or(Value::Null)
}

#[test]
fn health_and_page() {
    let addr = start();
    let (code, body) = http(&addr, "GET", "/health", None);
    assert_eq!(code, 200);
    assert_eq!(json_body(&body)["status"], "ok");
    let (code, page) = http(&addr, "GET", "/", None);
    assert_eq!(code, 200);
    assert!(page.contains("IAM"));
}

#[test]
fn gate_and_rules_comment() {
    std::env::remove_var("LLM_GATEWAY_URL");
    let addr = start();
    for (scenario, code) in [("shared-role", 409), ("partial-read", 409), ("narrow-grant", 409), ("internal-read", 200)] {
        let (c, b) = http(&addr, "POST", "/api/reviews", Some(&serde_json::json!({"scenario": scenario})));
        assert_eq!(c, 200);
        let rev = json_body(&b);
        let path = format!("/api/reviews/{}/approve", rev["id"].as_str().unwrap());
        let (ac, ab) = http(&addr, "POST", &path, Some(&serde_json::json!({"approver": "data owner"})));
        assert_eq!(ac, code, "{scenario}: {ab}");
    }
    let (_, b) = http(&addr, "POST", "/api/reviews", Some(&serde_json::json!({"scenario": "shared-role"})));
    let rev = json_body(&b);
    let path = format!("/api/reviews/{}/narrate", rev["id"].as_str().unwrap());
    let (c, b) = http(&addr, "POST", &path, Some(&serde_json::json!({})));
    assert_eq!(c, 200);
    assert_eq!(json_body(&b)["narration"]["source"], "rules");
}

#[test]
fn pasted_plan_round_trip_and_bad_input() {
    let addr = start();
    let (c, b) = http(&addr, "GET", "/api/scenarios/shared-role/input", None);
    assert_eq!(c, 200);
    let body = json_body(&b);
    let (c, b) = http(&addr, "POST", "/api/reviews/plan", Some(&body));
    assert_eq!(c, 200);
    assert_eq!(json_body(&b)["verdict"]["decision"], "block");
    for bad in [
        serde_json::json!({}),
        serde_json::json!({"resource_changes": [1]}),
        serde_json::json!({"resource_changes": [{"address": "a", "type": "aws_lambda_function", "change": {"after": 5}}]}),
    ] {
        let (c, _) = http(&addr, "POST", "/api/reviews/plan", Some(&serde_json::json!({"plan": bad})));
        assert_eq!(c, 422, "{bad}");
    }
}

#[test]
fn eval_endpoint_passes_gate() {
    let addr = start();
    let (c, b) = http(&addr, "GET", "/api/eval", None);
    assert_eq!(c, 200);
    let e = json_body(&b);
    assert_eq!(e["gate"]["passed"], true);
    assert!(e["diff_only"]["correct"].as_u64().unwrap() < e["reviewer"]["correct"].as_u64().unwrap());
}
