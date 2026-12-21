//! Hash-chained audit log: each entry commits to the one before it, so an edit anywhere breaks verification.

use serde_json::{json, Value};
use sha2::{Digest, Sha256};

#[derive(Clone, Debug, Default)]
pub struct AuditLog {
    pub entries: Vec<Value>,
}

fn digest(prev: &str, body: &Value) -> String {
    let mut h = Sha256::new();
    h.update(prev.as_bytes());
    h.update(body.to_string().as_bytes());
    format!("{:x}", h.finalize())
}

fn now_hms() -> String {
    let secs = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    format!("{:02}:{:02}:{:02}", (secs / 3600) % 24, (secs / 60) % 60, secs % 60)
}

impl AuditLog {
    pub fn add(&mut self, actor: &str, event: &str, detail: Value) -> Value {
        let prev = match self.entries.last().and_then(|e| e.get("hash")).and_then(Value::as_str) {
            Some(p) => p.to_string(),
            None => "0".repeat(64),
        };
        let body = json!({"seq": self.entries.len() + 1, "ts": now_hms(), "actor": actor, "event": event, "detail": detail});
        let hash = digest(&prev, &body);
        let mut entry = body.as_object().cloned().unwrap_or_default();
        entry.insert("prev".to_string(), Value::String(prev));
        entry.insert("hash".to_string(), Value::String(hash));
        let v = Value::Object(entry);
        self.entries.push(v.clone());
        v
    }

    pub fn verify(&self) -> bool {
        let mut prev = "0".repeat(64);
        for e in &self.entries {
            let Some(obj) = e.as_object() else { return false };
            let body = json!({
                "seq": obj.get("seq"), "ts": obj.get("ts"), "actor": obj.get("actor"),
                "event": obj.get("event"), "detail": obj.get("detail")
            });
            let prev_ok = obj.get("prev").and_then(Value::as_str) == Some(prev.as_str());
            let hash_ok = obj.get("hash").and_then(Value::as_str).map(|h| h == digest(&prev, &body)).unwrap_or(false);
            if !prev_ok || !hash_ok {
                return false;
            }
            prev = obj.get("hash").and_then(Value::as_str).unwrap_or("").to_string();
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn chain_breaks_on_tamper() {
        let mut a = AuditLog::default();
        a.add("reviewer", "review_run", json!({"verdict": "pass"}));
        a.add("data owner", "approved", json!({"findings": []}));
        assert!(a.verify());
        a.entries[0]["detail"]["verdict"] = json!("block");
        assert!(!a.verify());
    }
}
