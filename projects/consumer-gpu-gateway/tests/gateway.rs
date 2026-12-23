use serde_json::{json, Value};
use std::{
    process::{Child, Command},
    time::Duration,
};

struct Gateway {
    child: Child,
    base: String,
    http: reqwest::Client,
}

impl Drop for Gateway {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

impl Gateway {
    async fn start(port: u16) -> Gateway {
        let child = Command::new(env!("CARGO_BIN_EXE_consumer-gpu-gateway"))
            .env("PORT", port.to_string())
            .spawn()
            .unwrap();
        let g = Gateway {
            child,
            base: format!("http://127.0.0.1:{port}"),
            http: reqwest::Client::new(),
        };
        for _ in 0..100 {
            if g.http.get(format!("{}/health", g.base)).send().await.is_ok() {
                return g;
            }
            tokio::time::sleep(Duration::from_millis(100)).await;
        }
        panic!("gateway did not start");
    }

    async fn chat(&self) -> reqwest::Response {
        let body =
            json!({"model": "llama-3.1-8b", "stream": true, "max_tokens": 20, "messages": [{"role": "user", "content": "hello there"}]});
        self.http
            .post(format!("{}/v1/chat/completions", self.base))
            .json(&body)
            .send()
            .await
            .unwrap()
    }

    async fn fault(&self, node: &str, fault: &str) {
        let r = self
            .http
            .post(format!("{}/api/fault", self.base))
            .json(&json!({"node": node, "fault": fault}))
            .send()
            .await
            .unwrap();
        assert_eq!(r.status(), 200);
    }

    async fn state(&self) -> Value {
        tokio::time::sleep(Duration::from_millis(200)).await;
        self.http
            .get(format!("{}/api/state", self.base))
            .send()
            .await
            .unwrap()
            .json()
            .await
            .unwrap()
    }
}

fn header(r: &reqwest::Response, name: &str) -> String {
    r.headers()[name].to_str().unwrap().to_string()
}

#[tokio::test]
async fn retries_an_unplugged_or_full_node_before_the_first_byte() {
    let g = Gateway::start(18310).await;
    let first = g.chat().await;
    let node = header(&first, "x-gateway-node");
    assert_eq!(header(&first, "x-gateway-attempts"), "1");
    assert!(first.text().await.unwrap().ends_with("data: [DONE]\n\n"));

    for fault in ["unplugged", "gaming"] {
        g.http.post(format!("{}/api/reset", g.base)).send().await.unwrap();
        g.fault(&node, fault).await;
        let r = g.chat().await;
        assert_eq!(r.status(), 200, "{fault}");
        assert_eq!(header(&r, "x-gateway-attempts"), "2", "{fault}");
        assert_ne!(header(&r, "x-gateway-node"), node);
        r.text().await.unwrap();
        g.fault(&node, "none").await;
    }
}

#[tokio::test]
async fn bills_only_delivered_tokens_when_a_stream_is_cut() {
    let g = Gateway::start(18320).await;
    let first = g.chat().await;
    let node = header(&first, "x-gateway-node");
    first.text().await.unwrap();
    g.http.post(format!("{}/api/reset", g.base)).send().await.unwrap();
    g.fault(&node, "drops").await;

    let r = g.chat().await;
    assert_eq!(header(&r, "x-gateway-node"), node);
    assert!(r.bytes().await.is_err(), "the client must see the cut");
    let s = g.state().await;
    assert_eq!(s["ledger"][0]["delivered_tokens"], 10);
    assert_eq!(s["totals"]["billed_tokens"], 10);
}

#[tokio::test]
async fn refuses_what_it_cannot_serve() {
    let g = Gateway::start(18330).await;
    let post = |body: Value| g.http.post(format!("{}/v1/chat/completions", g.base)).json(&body).send();
    assert_eq!(post(json!({"model": "nope"})).await.unwrap().status(), 404);
    for name in ["attic-4090", "dorm-3080", "garage-7900xtx", "den-3090"] {
        g.fault(name, "gaming").await;
    }
    assert_eq!(g.chat().await.status(), 503);
    let s = g.state().await;
    assert_eq!(s["totals"]["billed_tokens"], 0);
    assert!(
        s["nodes"].as_array().unwrap().iter().all(|n| n["kv_used"] == 0),
        "no leaked reservations"
    );
}

#[tokio::test]
async fn load_and_batch_run_through_the_proxy() {
    let g = Gateway::start(18340).await;
    let r: Value = g
        .http
        .post(format!("{}/api/traffic", g.base))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(r["completed"], 40);
    assert_eq!(g.http.post(format!("{}/api/batch", g.base)).send().await.unwrap().status(), 202);
    for _ in 0..300 {
        let s = g.state().await;
        if s["batch"]["done"] == 60 {
            assert_eq!(s["totals"]["requests"], 100);
            assert_eq!(s["totals"]["generated_tokens"], s["totals"]["billed_tokens"]);
            return;
        }
    }
    panic!("batch did not finish");
}

#[tokio::test]
async fn embeddings_are_billed_on_input() {
    let g = Gateway::start(18350).await;
    let r = g
        .http
        .post(format!("{}/v1/embeddings", g.base))
        .json(&json!({"model": "bge-small", "input": "one two three"}))
        .send()
        .await
        .unwrap();
    assert_eq!(r.status(), 200);
    r.text().await.unwrap();
    let s = g.state().await;
    assert_eq!(s["ledger"][0]["prompt_tokens"], 3);
    assert_eq!(s["ledger"][0]["delivered_tokens"], 0);
}
