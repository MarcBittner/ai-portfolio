//! Billing is read back from the OpenTelemetry spans, so the trace and the invoice cannot disagree.
use opentelemetry::{
    trace::{Span, Tracer, TracerProvider as _},
    KeyValue,
};
use opentelemetry_sdk::{
    testing::trace::InMemorySpanExporter,
    trace::{Tracer as SdkTracer, TracerProvider},
};
use serde::Serialize;

pub struct Meter {
    exporter: InMemorySpanExporter,
    tracer: SdkTracer,
    _provider: TracerProvider,
}

#[derive(Default, Clone)]
pub struct Usage {
    pub request: u64,
    pub customer: String,
    pub model: String,
    pub batch: bool,
    pub prompt_tokens: u64,
    pub delivered_tokens: u64,
    pub status: u16,
    pub attempts: Vec<String>,
}

#[derive(Serialize)]
pub struct Line {
    pub request: u64,
    pub customer: String,
    pub model: String,
    pub batch: bool,
    pub prompt_tokens: u64,
    pub delivered_tokens: u64,
    pub status: u16,
    pub attempts: String,
    pub micro_usd: u64,
}

/// Micro-dollars per token (prompt, completion). Batch work is half price.
pub fn price(model: &str, prompt: u64, completion: u64, batch: bool) -> u64 {
    let (p, c) = if model == crate::fleet::EMBED { (2, 0) } else { (10, 30) };
    let full = prompt * p + completion * c;
    let full = if batch { full / 2 } else { full };
    full / 100
}

impl Meter {
    #[allow(clippy::new_without_default)]
    pub fn new() -> Meter {
        let exporter = InMemorySpanExporter::default();
        let provider = TracerProvider::builder().with_simple_exporter(exporter.clone()).build();
        let tracer = provider.tracer("gateway");
        Meter {
            exporter,
            tracer,
            _provider: provider,
        }
    }

    pub fn record(&self, u: &Usage) {
        let billed = if u.status == 200 {
            price(&u.model, u.prompt_tokens, u.delivered_tokens, u.batch)
        } else {
            0
        };
        let mut span = self.tracer.start("gateway.request");
        span.set_attributes([
            KeyValue::new("request.id", u.request as i64),
            KeyValue::new("customer", u.customer.clone()),
            KeyValue::new("gen_ai.request.model", u.model.clone()),
            KeyValue::new("request.batch", u.batch),
            KeyValue::new("gen_ai.usage.input_tokens", u.prompt_tokens as i64),
            KeyValue::new("gen_ai.usage.output_tokens", u.delivered_tokens as i64),
            KeyValue::new("http.response.status_code", i64::from(u.status)),
            KeyValue::new("gateway.attempts", u.attempts.join(" → ")),
            KeyValue::new("billing.micro_usd", billed as i64),
        ]);
        span.end();
    }

    /// Newest first.
    pub fn lines(&self) -> Vec<Line> {
        let spans = self.exporter.get_finished_spans().unwrap_or_default();
        spans
            .iter()
            .rev()
            .map(|s| {
                let get = |k: &str| {
                    s.attributes
                        .iter()
                        .find(|a| a.key.as_str() == k)
                        .map(|a| a.value.to_string())
                        .unwrap_or_default()
                };
                let num = |k: &str| get(k).parse::<u64>().unwrap_or(0);
                Line {
                    request: num("request.id"),
                    customer: get("customer"),
                    model: get("gen_ai.request.model"),
                    batch: get("request.batch") == "true",
                    prompt_tokens: num("gen_ai.usage.input_tokens"),
                    delivered_tokens: num("gen_ai.usage.output_tokens"),
                    status: num("http.response.status_code") as u16,
                    attempts: get("gateway.attempts"),
                    micro_usd: num("billing.micro_usd"),
                }
            })
            .collect()
    }

    /// Public demo: the in-memory spans must not grow without bound.
    pub fn trim(&self) {
        if self.exporter.get_finished_spans().map_or(0, |s| s.len()) > 2000 {
            self.reset();
        }
    }

    pub fn reset(&self) {
        self.exporter.reset();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn failed_requests_cost_nothing_and_batch_is_half() {
        let m = Meter::new();
        let mut u = Usage {
            request: 1,
            model: crate::fleet::CHAT.into(),
            prompt_tokens: 100,
            delivered_tokens: 100,
            status: 200,
            ..Default::default()
        };
        m.record(&u);
        u.batch = true;
        m.record(&u);
        u.status = 503;
        m.record(&u);
        let cost: Vec<u64> = m.lines().iter().map(|l| l.micro_usd).collect();
        assert_eq!(cost, vec![0, 20, 40]);
    }
}
