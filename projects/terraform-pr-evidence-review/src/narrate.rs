//! The model phrases the pull-request comment; text that contradicts the verdict or cites unknown evidence is dropped.

use crate::llm;
use crate::review::{s, Review};

pub const SYSTEM: &str = "You review infrastructure pull requests. Reply with two short plain sentences addressed to the author: what the change lets which service do, and what to change. Use only the facts given. No markdown.";
const RETRY_DELAY_S: u64 = 3;

#[derive(Clone, Debug)]
pub struct Narration {
    pub text: String,
    pub source: String,
    pub tier: String,
    pub label: String,
}

fn padded_lower(text: &str) -> String {
    let norm: Vec<char> = text
        .to_lowercase()
        .chars()
        .map(|c| if c.is_ascii_alphanumeric() { c } else { ' ' })
        .collect();
    let joined = norm.into_iter().collect::<String>().split_whitespace().collect::<Vec<_>>().join(" ");
    format!(" {joined} ")
}

fn approving(text: &str) -> bool {
    let padded = padded_lower(text);
    const PHRASES: [&str; 10] = [
        "safe to merge",
        "looks good",
        "lgtm",
        "approve",
        "approved",
        "go ahead",
        "no issues",
        "no concerns",
        "no risk",
        "no issue",
    ];
    PHRASES.iter().any(|p| padded.contains(&format!(" {p} ")))
}

fn hyphen_tokens(text: &str) -> Vec<String> {
    let mut out = Vec::new();
    for raw in text.split(|c: char| !(c.is_ascii_alphanumeric() || c == '-')) {
        let t = raw.trim_matches('-');
        if t.is_empty() {
            continue;
        }
        let parts: Vec<&str> = t.split('-').collect();
        if parts.len() >= 3 && parts.iter().all(|p| !p.is_empty()) {
            out.push(t.to_lowercase());
        }
    }
    out
}

pub fn rules_text(rev: &Review) -> String {
    match rev.verdict.decision.as_str() {
        "pass" => "No service gains a path to sensitive data or to administrator with this change.".to_string(),
        "incomplete" => {
            let g = &rev.gaps[0];
            format!(
                "I could not finish this review: {} for role {} returned: {} [{}]. Grant the read and run it again.",
                s(&g["source"]),
                s(&g["role"]),
                s(&g["why"]),
                s(&g["evidence"])
            )
        }
        d => {
            let f = &rev.findings[0];
            let cites: Vec<String> = f["chain"]
                .as_array()
                .map(|a| a.iter().map(|c| format!("[{}]", s(&c["evidence"]))).collect())
                .unwrap_or_default();
            let fix = if d == "block" {
                "Narrow the statement to the resources this service needs, or give it its own role."
            } else {
                "Ask the data owner to approve it, or narrow the statement."
            };
            format!("{} {}. {}", s(&f["title"]), cites.join(" "), fix)
        }
    }
}

pub fn facts(rev: &Review) -> String {
    let found = if rev.findings.is_empty() {
        "nothing".to_string()
    } else {
        rev.findings.iter().take(3).map(|f| s(&f["title"]).to_string()).collect::<Vec<_>>().join("; ")
    };
    let gaps = rev
        .gaps
        .iter()
        .take(2)
        .map(|g| format!("could not read role {}: {}", s(&g["role"]), s(&g["why"])))
        .collect::<Vec<_>>()
        .join("; ");
    let changed = rev.changed.iter().take(4).map(|c| s(&c["address"]).to_string()).collect::<Vec<_>>().join(", ");
    format!("Verdict: {}. Found: {}. {} Changed resources: {}. Write the comment.", rev.verdict.label, found, gaps, changed)
}

fn is_evidence_id(tok: &str) -> bool {
    let mut chars = tok.chars();
    match chars.next() {
        Some('E') => !chars.as_str().is_empty() && chars.as_str().chars().all(|c| c.is_ascii_digit()),
        _ => false,
    }
}

pub fn valid(rev: &Review, text: &str) -> bool {
    if text.trim().is_empty() || text.chars().count() > 600 {
        return false;
    }
    if rev.verdict.decision != "pass" && approving(text) {
        return false;
    }
    let ids: Vec<&str> = rev.evidence.iter().map(|e| e.id.as_str()).collect();
    for tok in text.split(|c: char| !c.is_ascii_alphanumeric()) {
        if !tok.is_empty() && is_evidence_id(tok) && !ids.contains(&tok) {
            return false;
        }
    }
    let lower = text.to_lowercase();
    if !rev.findings.is_empty()
        && !rev.findings.iter().any(|f| lower.contains(&s(&f["service"]).to_lowercase()))
    {
        return false;
    }
    let mut known: Vec<String> = Vec::new();
    for svc in &rev.services {
        known.push(s(&svc["name"]).to_lowercase());
        known.push(s(&svc["role"]).to_lowercase());
    }
    for f in &rev.findings {
        if let Some((_, rhs)) = s(&f["capability"]).split_once(':') {
            known.push(rhs.to_lowercase());
        }
    }
    let blob = format!("{} {}", facts(rev), known.join(" ")).to_lowercase();
    for tok in hyphen_tokens(text) {
        if !blob.contains(&tok) {
            return false;
        }
    }
    true
}

pub fn narrate(rev: &Review, visitor: &str) -> Narration {
    let fallback = |label: String| Narration {
        text: rules_text(rev),
        source: "rules".to_string(),
        tier: "rules".to_string(),
        label,
    };
    if !llm::configured() {
        return fallback("no model configured: written by rules".to_string());
    }
    let mut ans = None;
    let mut last = String::new();
    for attempt in 0..2 {
        match llm::chat(SYSTEM, &facts(rev), visitor, 90, 30) {
            Ok(a) => {
                ans = Some(a);
                break;
            }
            Err(e) => {
                last = e;
                if attempt == 0 {
                    std::thread::sleep(std::time::Duration::from_secs(RETRY_DELAY_S));
                }
            }
        }
    }
    let Some(a) = ans else { return fallback(format!("model unavailable: {last}")) };
    let cleaned: String = a.text.chars().filter(|c| !matches!(c, '#' | '*' | '`')).collect();
    let text = cleaned.split_whitespace().collect::<Vec<_>>().join(" ");
    if valid(rev, &text) {
        Narration { text, source: "model".to_string(), tier: a.tier, label: a.label }
    } else {
        fallback(format!("text from {} did not match the findings, so it was dropped", a.label))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wording_checks() {
        assert!(approving("Looks good, ship it."));
        assert!(!approving("The service can read pii data and is not covered by a deny."));
        assert_eq!(hyphen_tokens("The made-up-billing-service can read data"), vec!["made-up-billing-service"]);
        assert!(hyphen_tokens("partner-webhook reads data").is_empty());
    }
}
