//! Routing, scoring, eviction and autoscaling. No I/O, so every rule is unit tested.
use serde::Serialize;
use std::collections::VecDeque;

const WINDOW: usize = 8;
const MIN_SAMPLES: usize = 3;
pub const TARGET_ACTIVE: usize = 5;
const PROBATION_TICKS: u32 = 3;

#[derive(Clone, Copy, PartialEq, Debug, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum State {
    Active,
    Standby,
    Evicted,
}

/// What the machine's owner is doing to it. The gateway never reads this to route.
#[derive(Clone, Copy, PartialEq, Debug, Serialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum Fault {
    #[default]
    None,
    Unplugged,
    Drops,
    Throttled,
    Gaming,
}

impl Fault {
    pub fn parse(s: &str) -> Option<Fault> {
        Some(match s {
            "none" => Fault::None,
            "unplugged" => Fault::Unplugged,
            "drops" => Fault::Drops,
            "throttled" => Fault::Throttled,
            "gaming" => Fault::Gaming,
            _ => return None,
        })
    }
}

#[derive(Clone, Copy)]
pub struct Outcome {
    pub ok: bool,
    pub tok_per_s: Option<f64>,
}

#[derive(Clone, Serialize)]
pub struct Node {
    pub name: &'static str,
    pub gpu: &'static str,
    pub engine: &'static str,
    pub quant: &'static str,
    pub models: &'static [&'static str],
    pub kv_capacity: u32,
    pub kv_used: u32,
    pub rated_tok_per_s: f64,
    pub cents_per_hour: f64,
    pub state: State,
    pub fault: Fault,
    pub note: String,
    pub inflight: u32,
    pub served: u64,
    pub generated_tokens: u64,
    #[serde(skip)]
    pub recent: VecDeque<Outcome>,
    #[serde(skip)]
    evicted_ticks: u32,
}

impl Node {
    pub fn success_rate(&self) -> f64 {
        if self.recent.is_empty() {
            return 1.0;
        }
        self.recent.iter().filter(|o| o.ok).count() as f64 / self.recent.len() as f64
    }

    pub fn measured_tok_per_s(&self) -> f64 {
        let v: Vec<f64> = self.recent.iter().filter_map(|o| o.tok_per_s).collect();
        if v.is_empty() {
            self.rated_tok_per_s
        } else {
            v.iter().sum::<f64>() / v.len() as f64
        }
    }

    pub fn throughput_per_dollar(&self) -> f64 {
        self.measured_tok_per_s() * 3600.0 / (self.cents_per_hour / 100.0)
    }

    /// Timing jitter must not reorder healthy nodes; only a real slowdown counts.
    fn routing_tok_per_s(&self) -> f64 {
        let measured = self.measured_tok_per_s();
        if measured >= self.rated_tok_per_s * 0.6 {
            self.rated_tok_per_s
        } else {
            measured
        }
    }

    fn score(&self) -> f64 {
        let free = 1.0 - f64::from(self.kv_used) / f64::from(self.kv_capacity);
        let ok = self.success_rate();
        self.routing_tok_per_s() * ok * ok * free / (1.0 + f64::from(self.inflight)) / self.cents_per_hour.sqrt()
    }
}

#[derive(Debug, PartialEq)]
pub enum NoRoute {
    UnknownModel,
    /// Every eligible node's KV cache is full: tell the caller to back off.
    Saturated,
    NoHealthyNode,
}

pub struct Fleet {
    pub nodes: Vec<Node>,
    pub events: VecDeque<String>,
}

#[allow(clippy::too_many_arguments)]
fn node(
    name: &'static str,
    gpu: &'static str,
    engine: &'static str,
    quant: &'static str,
    models: &'static [&'static str],
    kv_capacity: u32,
    rated_tok_per_s: f64,
    cents_per_hour: f64,
    state: State,
) -> Node {
    Node {
        name,
        gpu,
        engine,
        quant,
        models,
        kv_capacity,
        kv_used: 0,
        rated_tok_per_s,
        cents_per_hour,
        state,
        fault: Fault::None,
        note: String::new(),
        inflight: 0,
        served: 0,
        generated_tokens: 0,
        recent: VecDeque::new(),
        evicted_ticks: 0,
    }
}

pub const CHAT: &str = "llama-3.1-8b";
pub const CHAT2: &str = "qwen2.5-7b";
pub const EMBED: &str = "bge-small";
pub const MODELS: [&str; 3] = [CHAT, CHAT2, EMBED];

impl Fleet {
    pub fn sample() -> Fleet {
        use State::{Active, Standby};
        const BOTH: &[&str] = &[CHAT, CHAT2, EMBED];
        const L: &[&str] = &[CHAT, EMBED];
        const Q: &[&str] = &[CHAT2, EMBED];
        Fleet {
            nodes: vec![
                node("attic-4090", "NVIDIA RTX 4090 24GB", "vLLM", "AWQ", BOTH, 6000, 120.0, 34.0, Active),
                node("dorm-3080", "NVIDIA RTX 3080 10GB", "vLLM", "GPTQ", L, 2400, 70.0, 16.0, Active),
                node(
                    "garage-7900xtx",
                    "AMD RX 7900 XTX 24GB",
                    "llama.cpp",
                    "GGUF Q4",
                    BOTH,
                    5200,
                    85.0,
                    24.0,
                    Active,
                ),
                node("den-3090", "NVIDIA RTX 3090 24GB", "vLLM", "FP8", BOTH, 5600, 90.0, 27.0, Active),
                node(
                    "cafe-4070",
                    "NVIDIA RTX 4070 12GB",
                    "llama.cpp",
                    "GGUF Q5",
                    Q,
                    2800,
                    62.0,
                    15.0,
                    Active,
                ),
                node(
                    "studio-4080",
                    "NVIDIA RTX 4080 16GB",
                    "vLLM",
                    "AWQ",
                    BOTH,
                    3800,
                    100.0,
                    29.0,
                    Standby,
                ),
                node(
                    "loft-6800",
                    "AMD RX 6800 XT 16GB",
                    "llama.cpp",
                    "GGUF Q4",
                    BOTH,
                    3600,
                    55.0,
                    14.0,
                    Standby,
                ),
            ],
            events: VecDeque::new(),
        }
    }

    pub fn log(&mut self, line: String) {
        self.events.push_front(line);
        self.events.truncate(30);
    }

    pub fn has_model(&self, model: &str) -> bool {
        self.nodes.iter().any(|n| n.models.contains(&model))
    }

    /// Picks the best active node not yet tried and reserves KV cache for the request.
    pub fn reserve(&mut self, model: &str, tokens: u32, tried: &[usize]) -> Result<usize, NoRoute> {
        if !self.has_model(model) {
            return Err(NoRoute::UnknownModel);
        }
        let eligible: Vec<usize> = (0..self.nodes.len())
            .filter(|&i| {
                let n = &self.nodes[i];
                n.state == State::Active && !tried.contains(&i) && n.models.contains(&model)
            })
            .collect();
        if eligible.is_empty() {
            return Err(NoRoute::NoHealthyNode);
        }
        let best = eligible
            .into_iter()
            .filter(|&i| self.nodes[i].kv_used + tokens <= self.nodes[i].kv_capacity)
            .max_by(|&a, &b| self.nodes[a].score().total_cmp(&self.nodes[b].score()))
            .ok_or(NoRoute::Saturated)?;
        let n = &mut self.nodes[best];
        n.kv_used += tokens;
        n.inflight += 1;
        Ok(best)
    }

    pub fn release(&mut self, i: usize, tokens: u32, outcome: Outcome) {
        let n = &mut self.nodes[i];
        n.kv_used = n.kv_used.saturating_sub(tokens);
        n.inflight = n.inflight.saturating_sub(1);
        if outcome.ok {
            n.served += 1;
        }
        n.recent.push_back(outcome);
        if n.recent.len() > WINDOW {
            n.recent.pop_front();
        }
    }

    /// One control-loop pass: evict underperformers, return nodes from probation, then scale.
    pub fn tick(&mut self) -> Vec<String> {
        let mut out = Vec::new();
        let mut per_dollar: Vec<f64> = self
            .nodes
            .iter()
            .filter(|n| n.state == State::Active)
            .map(Node::throughput_per_dollar)
            .collect();
        per_dollar.sort_by(f64::total_cmp);
        let median = per_dollar.get(per_dollar.len() / 2).copied().unwrap_or(0.0);

        for n in &mut self.nodes {
            match n.state {
                State::Evicted => {
                    n.evicted_ticks += 1;
                    if n.evicted_ticks >= PROBATION_TICKS {
                        n.state = State::Standby;
                        n.recent.clear();
                        n.note = "back from probation".into();
                        out.push(format!("{}: probation over, back to standby", n.name));
                    }
                }
                State::Active if n.recent.len() >= 2 => {
                    let why = if n.success_rate() < 0.7 {
                        Some(format!("{:.0}% of recent attempts failed", (1.0 - n.success_rate()) * 100.0))
                    } else if n.recent.len() >= MIN_SAMPLES && n.throughput_per_dollar() < median * 0.4 {
                        Some(format!(
                            "{:.0} tok/s measured, rated {:.0}: too little throughput per dollar",
                            n.measured_tok_per_s(),
                            n.rated_tok_per_s
                        ))
                    } else {
                        None
                    };
                    if let Some(why) = why {
                        n.state = State::Evicted;
                        n.evicted_ticks = 0;
                        out.push(format!("evicted {}: {why}", n.name));
                        n.note = why;
                    }
                }
                _ => {}
            }
        }

        let used: u32 = self.active().map(|n| n.kv_used).sum();
        let cap: u32 = self.active().map(|n| n.kv_capacity).sum();
        let busy = cap > 0 && f64::from(used) / f64::from(cap) > 0.6;
        let want = if busy { self.active().count() + 1 } else { TARGET_ACTIVE };
        while self.active().count() < want {
            let pick = (0..self.nodes.len())
                .filter(|&i| self.nodes[i].state == State::Standby)
                .max_by(|&a, &b| {
                    self.nodes[a]
                        .throughput_per_dollar()
                        .total_cmp(&self.nodes[b].throughput_per_dollar())
                });
            let Some(i) = pick else { break };
            let n = &mut self.nodes[i];
            n.state = State::Active;
            n.note = "added by autoscaler".into();
            out.push(format!("added {} to keep {want} nodes serving", n.name));
        }
        while !busy && self.active().count() > TARGET_ACTIVE {
            let pick = (0..self.nodes.len())
                .filter(|&i| self.nodes[i].state == State::Active && self.nodes[i].inflight == 0)
                .min_by(|&a, &b| {
                    self.nodes[a]
                        .throughput_per_dollar()
                        .total_cmp(&self.nodes[b].throughput_per_dollar())
                });
            let Some(i) = pick else { break };
            let n = &mut self.nodes[i];
            n.state = State::Standby;
            n.note = "drained: spare capacity".into();
            out.push(format!("drained {}: more nodes than the load needs", n.name));
        }
        if out.is_empty() {
            out.push("control tick: no change".into());
        }
        for line in &out {
            self.log(line.clone());
        }
        out
    }

    fn active(&self) -> impl Iterator<Item = &Node> {
        self.nodes.iter().filter(|n| n.state == State::Active)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ok(tps: f64) -> Outcome {
        Outcome {
            ok: true,
            tok_per_s: Some(tps),
        }
    }
    const FAIL: Outcome = Outcome {
        ok: false,
        tok_per_s: None,
    };

    #[test]
    fn retry_never_returns_a_tried_node() {
        let mut f = Fleet::sample();
        let a = f.reserve(CHAT, 100, &[]).unwrap();
        let b = f.reserve(CHAT, 100, &[a]).unwrap();
        assert_ne!(a, b);
    }

    #[test]
    fn full_kv_cache_is_backpressure_not_overcommit() {
        let mut f = Fleet::sample();
        let mut n = 0;
        while f.reserve(CHAT, 2000, &[]).is_ok() {
            n += 1;
        }
        assert!(n > 0);
        assert_eq!(f.reserve(CHAT, 2000, &[]), Err(NoRoute::Saturated));
        assert!(f.nodes.iter().all(|x| x.kv_used <= x.kv_capacity));
        assert_eq!(f.reserve("gpt-x", 1, &[]), Err(NoRoute::UnknownModel));
    }

    #[test]
    fn tick_evicts_failing_and_slow_nodes_and_replaces_them() {
        let mut f = Fleet::sample();
        for _ in 0..4 {
            f.release(0, 0, FAIL);
            f.release(1, 0, ok(8.0));
            f.release(2, 0, ok(85.0));
        }
        f.tick();
        assert_eq!(f.nodes[0].state, State::Evicted);
        assert_eq!(f.nodes[1].state, State::Evicted);
        assert_eq!(f.nodes[2].state, State::Active);
        assert_eq!(f.active().count(), TARGET_ACTIVE);
    }

    #[test]
    fn evicted_node_returns_after_probation() {
        let mut f = Fleet::sample();
        for _ in 0..4 {
            f.release(0, 0, FAIL);
        }
        f.tick();
        for _ in 0..PROBATION_TICKS {
            f.tick();
        }
        assert_ne!(f.nodes[0].state, State::Evicted);
    }
}
