//! Shared-gateway client. Returns the tier that answered so the UI can label it.

use std::io::Write;
use std::process::{Command, Stdio};

use serde_json::Value;

pub struct Answer {
    pub text: String,
    pub tier: String,
    pub label: String,
}

pub fn configured() -> bool {
    std::env::var("LLM_GATEWAY_URL").map(|v| !v.trim().is_empty()).unwrap_or(false)
}

pub fn chat(system: &str, prompt: &str, visitor: &str, max_tokens: u32, timeout_s: u32) -> Result<Answer, String> {
    let base = std::env::var("LLM_GATEWAY_URL").unwrap_or_default();
    let base = base.trim().trim_end_matches('/').to_string();
    if base.is_empty() {
        return Err("LLM_GATEWAY_URL not set".to_string());
    }
    let payload = serde_json::json!({
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "max_tokens": max_tokens
    })
    .to_string();
    let url = format!("{base}/v1/chat/completions");
    let mut child = Command::new("curl")
        .args([
            "-sS",
            "-m",
            &timeout_s.to_string(),
            "-X",
            "POST",
            &url,
            "-H",
            "content-type: application/json",
            "-H",
            &format!("x-visitor-id: {visitor}"),
            "--data-binary",
            "@-",
            "-w",
            "\n%{http_code}",
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("gateway unreachable: {e}"))?;
    {
        let mut stdin = child.stdin.take().ok_or("gateway unreachable: no stdin")?;
        stdin.write_all(payload.as_bytes()).map_err(|e| format!("gateway unreachable: {e}"))?;
    }
    let out = child.wait_with_output().map_err(|e| format!("gateway unreachable: {e}"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        return Err(format!("gateway unreachable: {}", err.trim()));
    }
    let stdout = String::from_utf8_lossy(&out.stdout);
    let (body, code) = match stdout.rfind('\n') {
        Some(i) => (&stdout[..i], stdout[i + 1..].trim()),
        None => ("", stdout.trim()),
    };
    let status: u16 = code.parse().unwrap_or(0);
    if status == 429 {
        return Err("rate limited".to_string());
    }
    if !(200..300).contains(&status) {
        return Err(format!("gateway HTTP {status}"));
    }
    let data: Value = serde_json::from_str(body).map_err(|e| format!("gateway unreachable: {e}"))?;
    let tier = data.get("x_tier").and_then(Value::as_str).unwrap_or("unknown").to_string();
    if tier == "offline" {
        return Err("gateway answered from its offline tier".to_string());
    }
    let text = data
        .get("choices")
        .and_then(Value::as_array)
        .and_then(|a| a.first())
        .and_then(|c| c.get("message"))
        .and_then(|m| m.get("content"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let label = data
        .get("x_label")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
        .or_else(|| data.get("model").and_then(Value::as_str))
        .unwrap_or("")
        .to_string();
    Ok(Answer { text, tier, label })
}
