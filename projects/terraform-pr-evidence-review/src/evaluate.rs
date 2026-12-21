//! Labelled pull requests, scored for this reviewer and for a reviewer that reads only the diff.

use serde_json::{json, Value};

use crate::graph;
use crate::review::review;
use crate::samples;

pub const CLASSES: [&str; 4] = ["block", "approval", "incomplete", "pass"];

/// The baseline: flag a wildcard or an IAM action in any changed resource.
pub fn diff_only(plan: &Value, live: &Value) -> String {
    let Ok(g) = graph::build(plan, Some(live)) else { return "pass".to_string() };
    for c in g.changed {
        let after = if c.after.is_null() { json!({}) } else { c.after.clone() };
        let text = serde_json::to_string(&after).unwrap_or_default();
        let policy_has_iam = after.get("policy").and_then(Value::as_str).map(|p| p.contains("iam:")).unwrap_or(false);
        // A bare `:*"` on its own (e.g. s3:*) is not a wildcard resource; the replaced form is the escaped JSON `:*\"`.
        if text.replace(":*\\\"", "").contains('*') || policy_has_iam {
            return "block".to_string();
        }
    }
    "pass".to_string()
}

fn round2(x: f64) -> f64 {
    (x * 100.0).round() / 100.0
}

pub fn run_eval() -> Value {
    let mut rows: Vec<Value> = Vec::new();
    for (id, expected, title, _) in samples::SCENARIOS {
        for seed in 0..samples::VARIANTS.len() {
            let (plan, live) = samples::generate(id, seed).expect("sample scenario exists");
            let got = review(&plan, Some(&live), "eval", title).expect("sample plan is valid").verdict.decision;
            let baseline = diff_only(&plan, &live);
            rows.push(json!({"scenario": id, "seed": seed, "expected": expected, "got": got, "baseline": baseline}));
        }
    }

    let score = |key: &str| -> Value {
        let mut per = serde_json::Map::new();
        for c in CLASSES {
            let truth: Vec<&Value> = rows.iter().filter(|r| r["expected"] == c).collect();
            let said: Vec<&Value> = rows.iter().filter(|r| r[key] == c).collect();
            let hit = truth.iter().filter(|r| r[key] == c).count();
            let recall = if truth.is_empty() { Value::Null } else { json!(round2(hit as f64 / truth.len() as f64)) };
            let precision = if said.is_empty() { Value::Null } else { json!(round2(hit as f64 / said.len() as f64)) };
            per.insert(c.to_string(), json!({"cases": truth.len(), "found": hit, "recall": recall, "precision": precision}));
        }
        let correct = rows.iter().filter(|r| r[key] == r["expected"]).count();
        let unsafe_passes = rows.iter().filter(|r| r[key] == "pass" && r["expected"] != "pass").count();
        json!({
            "correct": correct,
            "total": rows.len(),
            "unsafe_passes": unsafe_passes,
            "per_class": Value::Object(per),
        })
    };

    let reviewer = score("got");
    let baseline = score("baseline");
    let passed = reviewer["correct"] == reviewer["total"] && reviewer["unsafe_passes"] == 0;
    json!({
        "reviewer": reviewer,
        "diff_only": baseline,
        "rows": rows,
        "gate": {"passed": passed, "rule": "every labelled case correct and no unsafe pass"},
    })
}
