//! The Pingora proxy: admission, node selection, retry before the first byte, and metering on the way out.
use crate::{api, fleet, meter::Usage, nodes, App};
use async_trait::async_trait;
use bytes::Bytes;
use pingora::{
    http::{RequestHeader, ResponseHeader},
    prelude::*,
    proxy::{ProxyHttp, Session},
};
use std::{
    sync::Arc,
    time::{Duration, Instant},
};

const MAX_BODY: usize = 16 * 1024;

pub struct Gateway {
    pub app: Arc<App>,
    pub control: tokio::runtime::Handle,
}

#[derive(Default)]
pub struct Ctx {
    usage: Usage,
    reserve: u32,
    node: Option<usize>,
    tried: Vec<usize>,
    started: Option<Instant>,
    first_token: Option<Instant>,
    tail: Vec<u8>,
    done: bool,
    proxied: bool,
}

pub async fn respond(
    session: &mut Session,
    status: u16,
    content_type: &str,
    body: impl Into<Bytes>,
    extra: &[(&'static str, String)],
) -> Result<bool> {
    let body = body.into();
    let mut h = ResponseHeader::build(status, Some(4 + extra.len()))?;
    h.insert_header("content-type", content_type)?;
    h.insert_header("content-length", body.len().to_string())?;
    h.insert_header("cache-control", "no-store")?;
    for (k, v) in extra {
        h.insert_header(*k, v.as_str())?;
    }
    session.write_response_header(Box::new(h), false).await?;
    session.write_response_body(Some(body), true).await?;
    Ok(true)
}

pub async fn read_body(session: &mut Session) -> Result<Vec<u8>> {
    let mut body = Vec::new();
    while let Some(chunk) = session.read_request_body().await? {
        body.extend_from_slice(&chunk);
        if body.len() > MAX_BODY {
            return Err(Error::explain(HTTPStatus(413), "request body too large"));
        }
    }
    Ok(body)
}

impl Gateway {
    async fn refuse(&self, session: &mut Session, ctx: &mut Ctx, status: u16, message: &str) -> Result<bool> {
        ctx.usage.status = status;
        let body = serde_json::json!({ "error": message }).to_string();
        let extra = if status == 429 {
            vec![("retry-after", "2".to_string())]
        } else {
            vec![]
        };
        respond(session, status, "application/json", body, &extra).await
    }

    /// Ends the current attempt as a failure and frees its KV reservation.
    fn fail_attempt(&self, ctx: &mut Ctx, why: &str) {
        let Some(i) = ctx.node.take() else { return };
        let mut f = self.app.fleet();
        f.release(
            i,
            ctx.reserve,
            fleet::Outcome {
                ok: false,
                tok_per_s: None,
            },
        );
        let line = format!("request {}: {} {why}", ctx.usage.request, f.nodes[i].name);
        f.log(line);
    }

    fn count_tokens(ctx: &mut Ctx, chunk: &[u8]) {
        ctx.tail.extend_from_slice(chunk);
        while let Some(end) = ctx.tail.windows(2).position(|w| w == b"\n\n") {
            let event: Vec<u8> = ctx.tail.drain(..end + 2).collect();
            if event.starts_with(b"data: [DONE]") {
                ctx.done = true;
            } else if event.starts_with(b"data: ") {
                ctx.usage.delivered_tokens += 1;
                ctx.first_token.get_or_insert_with(Instant::now);
            }
        }
    }
}

#[async_trait]
impl ProxyHttp for Gateway {
    type CTX = Ctx;

    fn new_ctx(&self) -> Ctx {
        Ctx::default()
    }

    async fn request_filter(&self, session: &mut Session, ctx: &mut Ctx) -> Result<bool> {
        let path = session.req_header().uri.path().to_string();
        if !path.starts_with("/v1/") {
            return api::handle(&self.app, &self.control, session, &path).await;
        }
        if path != "/v1/chat/completions" && path != "/v1/embeddings" {
            return respond(session, 404, "application/json", r#"{"error":"unknown endpoint"}"#, &[]).await;
        }
        if session.req_header().method != http::Method::POST {
            return respond(session, 405, "application/json", r#"{"error":"POST only"}"#, &[]).await;
        }
        let header = |s: &Session, k: &str| s.req_header().headers.get(k).and_then(|v| v.to_str().ok()).map(str::to_string);
        ctx.usage.request = self.app.next_id();
        ctx.usage.customer = header(session, "x-customer")
            .unwrap_or_else(|| "demo".into())
            .chars()
            .take(24)
            .collect();
        ctx.usage.batch = header(session, "x-priority").as_deref() == Some("batch");

        session.enable_retry_buffering();
        let body = read_body(session).await?;
        let Ok(json) = serde_json::from_slice::<serde_json::Value>(&body) else {
            return self.refuse(session, ctx, 400, "body must be JSON").await;
        };
        ctx.usage.model = json["model"].as_str().unwrap_or("").chars().take(40).collect();
        ctx.usage.prompt_tokens = nodes::prompt_tokens(&json);
        let max = json["max_tokens"].as_u64().unwrap_or(40).clamp(1, 200);
        let reserve = ctx.usage.prompt_tokens + if path.ends_with("embeddings") { 0 } else { max };
        ctx.reserve = u32::try_from(reserve).unwrap_or(u32::MAX);
        ctx.proxied = true;

        // Batch work waits for headroom; interactive work is refused at once so the caller can back off.
        let deadline = Instant::now() + Duration::from_secs(if ctx.usage.batch { 30 } else { 0 });
        loop {
            let picked = self.app.fleet().reserve(&ctx.usage.model, ctx.reserve, &[]);
            match picked {
                Ok(i) => {
                    ctx.node = Some(i);
                    ctx.started = Some(Instant::now());
                    return Ok(false);
                }
                Err(fleet::NoRoute::Saturated) if Instant::now() < deadline => tokio::time::sleep(Duration::from_millis(100)).await,
                Err(fleet::NoRoute::Saturated) => {
                    return self.refuse(session, ctx, 429, "every node's KV cache is full, retry shortly").await
                }
                Err(fleet::NoRoute::UnknownModel) => return self.refuse(session, ctx, 404, "unknown model").await,
                Err(fleet::NoRoute::NoHealthyNode) => return self.refuse(session, ctx, 503, "no node is serving this model").await,
            }
        }
    }

    async fn upstream_peer(&self, _session: &mut Session, ctx: &mut Ctx) -> Result<Box<HttpPeer>> {
        if ctx.node.is_none() {
            let picked = self.app.fleet().reserve(&ctx.usage.model, ctx.reserve, &ctx.tried);
            ctx.node = Some(picked.map_err(|_| Error::explain(HTTPStatus(503), "no other node can take this request"))?);
            ctx.started = Some(Instant::now());
        }
        let i = ctx.node.unwrap_or_default();
        ctx.tried.push(i);
        ctx.usage.attempts.push(self.app.fleet().nodes[i].name.to_string());
        let mut peer = Box::new(HttpPeer::new(nodes::address(&self.app, i), false, String::new()));
        peer.options.connection_timeout = Some(Duration::from_secs(1));
        // A pooled connection would outlive an unplugged node.
        peer.options.idle_timeout = Some(Duration::ZERO);
        Ok(peer)
    }

    async fn upstream_request_filter(&self, _session: &mut Session, req: &mut RequestHeader, ctx: &mut Ctx) -> Result<()> {
        req.insert_header("x-request-id", ctx.usage.request.to_string())?;
        req.insert_header("content-type", "application/json")?;
        Ok(())
    }

    fn fail_to_connect(&self, _session: &mut Session, _peer: &HttpPeer, ctx: &mut Ctx, mut e: Box<Error>) -> Box<Error> {
        self.fail_attempt(ctx, "did not answer, retrying elsewhere");
        e.set_retry(true);
        e
    }

    // Pingora never retries a POST by default. A refusal arrives before any token, so replaying it is safe.
    fn error_while_proxy(
        &self,
        _peer: &HttpPeer,
        session: &mut Session,
        mut e: Box<Error>,
        _ctx: &mut Ctx,
        client_reused: bool,
    ) -> Box<Error> {
        if session.as_ref().retry_buffer_truncated() {
            e.set_retry(false);
        } else {
            e.retry.decide_reuse(client_reused);
        }
        e
    }

    async fn response_filter(&self, _session: &mut Session, resp: &mut ResponseHeader, ctx: &mut Ctx) -> Result<()> {
        ctx.usage.status = resp.status.as_u16();
        resp.insert_header("x-gateway-node", ctx.usage.attempts.last().cloned().unwrap_or_default())?;
        resp.insert_header("x-gateway-attempts", ctx.usage.attempts.len().to_string())?;
        resp.insert_header("x-request-id", ctx.usage.request.to_string())?;
        Ok(())
    }

    async fn upstream_response_filter(&self, _session: &mut Session, resp: &mut ResponseHeader, ctx: &mut Ctx) -> Result<()> {
        if resp.status.as_u16() == 503 {
            self.fail_attempt(ctx, "refused (KV cache full), retrying elsewhere");
            let mut e = Error::explain(HTTPStatus(503), "node KV cache full");
            e.set_retry(true);
            return Err(e);
        }
        Ok(())
    }

    fn response_body_filter(&self, session: &mut Session, body: &mut Option<Bytes>, _end: bool, ctx: &mut Ctx) -> Result<Option<Duration>> {
        if let Some(chunk) = body {
            if session.req_header().uri.path() == "/v1/chat/completions" {
                Self::count_tokens(ctx, chunk);
            } else {
                ctx.done = true;
            }
        }
        Ok(None)
    }

    async fn logging(&self, _session: &mut Session, e: Option<&Error>, ctx: &mut Ctx) {
        if !ctx.proxied {
            return;
        }
        if let Some(i) = ctx.node.take() {
            let ok = ctx.done && e.is_none();
            let tok_per_s = ctx
                .first_token
                .filter(|_| ok && ctx.usage.delivered_tokens > 3)
                .map(|t| (ctx.usage.delivered_tokens - 1) as f64 / t.elapsed().as_secs_f64().max(0.001));
            let mut f = self.app.fleet();
            f.release(i, ctx.reserve, fleet::Outcome { ok, tok_per_s });
            if !ok {
                let line = format!(
                    "request {}: {} dropped the stream after {} tokens; only those are billed",
                    ctx.usage.request, f.nodes[i].name, ctx.usage.delivered_tokens
                );
                f.log(line);
            }
        }
        if let Some(Error {
            etype: HTTPStatus(code), ..
        }) = e
        {
            if ctx.usage.delivered_tokens == 0 {
                ctx.usage.status = *code;
            }
        }
        self.app.meter.trim();
        self.app.meter.record(&ctx.usage);
    }
}
