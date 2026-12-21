//! Effective permissions from IAM policy documents: an explicit Deny beats any Allow.

use serde_json::Value;

#[derive(Clone, Debug, PartialEq)]
pub struct Statement {
    pub effect: String,
    pub actions: Vec<String>,
    pub resources: Vec<String>,
    pub conditional: bool,
    pub source: String,
}

fn strings(v: Option<&Value>) -> Vec<String> {
    match v {
        Some(Value::String(s)) => vec![s.clone()],
        Some(Value::Array(a)) => a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect(),
        _ => Vec::new(),
    }
}

/// Raises an error on anything it cannot read, so the caller reports it instead of treating it as empty.
pub fn statements(document: &Value, source: &str) -> Result<Vec<Statement>, String> {
    let owned: Value;
    let doc: &Value = match document {
        Value::String(s) => {
            owned = serde_json::from_str(s).map_err(|_| "not a policy document".to_string())?;
            &owned
        }
        other => other,
    };
    let obj = doc.as_object().ok_or("not a policy document")?;
    let raw = obj.get("Statement").ok_or("not a policy document")?;
    let items: Vec<&Value> = match raw {
        Value::Array(a) => a.iter().collect(),
        Value::Object(_) => vec![raw],
        _ => return Err("not a policy document".to_string()),
    };
    let mut out = Vec::new();
    for s in items {
        let o = s.as_object().ok_or("statement without an Effect")?;
        let effect = o.get("Effect").and_then(Value::as_str).unwrap_or("");
        if effect != "Allow" && effect != "Deny" {
            return Err("statement without an Effect".to_string());
        }
        if o.contains_key("NotAction") || o.contains_key("NotResource") {
            return Err("NotAction / NotResource is not evaluated".to_string());
        }
        out.push(Statement {
            effect: effect.to_string(),
            actions: strings(o.get("Action")),
            resources: strings(o.get("Resource")),
            conditional: o.contains_key("Condition"),
            source: source.to_string(),
        });
    }
    Ok(out)
}

fn glob(pattern: &str, text: &str, case_insensitive: bool) -> bool {
    let p: Vec<char> = if case_insensitive { pattern.to_lowercase().chars().collect() } else { pattern.chars().collect() };
    let t: Vec<char> = if case_insensitive { text.to_lowercase().chars().collect() } else { text.chars().collect() };
    let (mut pi, mut ti) = (0usize, 0usize);
    let (mut star, mut mark) = (usize::MAX, 0usize);
    while ti < t.len() {
        if pi < p.len() && (p[pi] == '?' || p[pi] == t[ti]) {
            pi += 1;
            ti += 1;
        } else if pi < p.len() && p[pi] == '*' {
            star = pi;
            mark = ti;
            pi += 1;
        } else if star != usize::MAX {
            pi = star + 1;
            mark += 1;
            ti = mark;
        } else {
            return false;
        }
    }
    while pi < p.len() && p[pi] == '*' {
        pi += 1;
    }
    pi == p.len()
}

pub fn matches(st: &Statement, action: &str, arn: &str) -> bool {
    st.actions.iter().any(|a| glob(a, action, true)) && st.resources.iter().any(|r| glob(r, arn, false))
}

/// The Allow that grants it, or None. A conditional Deny is not trusted to block.
pub fn allowed(sts: &[Statement], action: &str, arn: &str) -> Option<Statement> {
    if sts.iter().any(|s| s.effect == "Deny" && !s.conditional && matches(s, action, arn)) {
        return None;
    }
    sts.iter().find(|s| s.effect == "Allow" && matches(s, action, arn)).cloned()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wildcard_and_case() {
        let st = Statement {
            effect: "Allow".into(),
            actions: vec!["S3:Get*".into()],
            resources: vec!["arn:aws:s3:::bucket/*".into()],
            conditional: false,
            source: "s".into(),
        };
        assert!(matches(&st, "s3:GetObject", "arn:aws:s3:::bucket/key"));
        assert!(!matches(&st, "s3:GetObject", "arn:aws:s3:::other/key"));
    }

    #[test]
    fn deny_beats_allow() {
        let allow = Statement { effect: "Allow".into(), actions: vec!["s3:*".into()], resources: vec!["*".into()], conditional: false, source: "a".into() };
        let deny = Statement { effect: "Deny".into(), actions: vec!["s3:GetObject".into()], resources: vec!["*".into()], conditional: false, source: "d".into() };
        assert!(allowed(&[allow.clone(), deny], "s3:GetObject", "arn:aws:s3:::b/k").is_none());
    }
}
