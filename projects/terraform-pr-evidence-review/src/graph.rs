//! Plan JSON plus a read of the live account, joined into service -> role -> policies, before and after the change.

use std::collections::BTreeMap;

use serde_json::Value;

use crate::iam::{self, Statement};

fn service_type(t: &str) -> Option<(&'static str, &'static str)> {
    match t {
        "aws_lambda_function" => Some(("function_name", "role")),
        "aws_ecs_task_definition" => Some(("family", "task_role_arn")),
        _ => None,
    }
}

fn data_field(t: &str) -> Option<&'static str> {
    match t {
        "aws_s3_bucket" => Some("bucket"),
        "aws_secretsmanager_secret" => Some("name"),
        "aws_dynamodb_table" => Some("name"),
        _ => None,
    }
}

fn is_iam_type(t: &str) -> bool {
    matches!(t, "aws_iam_policy" | "aws_iam_role_policy" | "aws_iam_role_policy_attachment")
}

fn truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

#[derive(Clone, Debug)]
pub struct Service {
    pub address: String,
    pub name: String,
    pub role: String,
    pub public: bool,
}

#[derive(Clone, Debug)]
pub struct Asset {
    pub address: String,
    pub name: String,
    pub kind: String,
    pub arn: String,
    pub data_class: String,
}

#[derive(Clone, Debug, Default)]
pub struct Side {
    pub services: BTreeMap<String, Service>,
    pub assets: BTreeMap<String, Asset>,
    pub grants: BTreeMap<String, Vec<Statement>>,
}

#[derive(Clone, Debug)]
pub struct Gap {
    pub role: String,
    pub source: String,
    pub why: String,
}

#[derive(Clone, Debug)]
pub struct Changed {
    pub address: String,
    pub kind: String,
    pub actions: Vec<String>,
    pub before: Value,
    pub after: Value,
}

#[derive(Clone, Debug)]
pub struct Graph {
    pub before: Side,
    pub after: Side,
    pub changed: Vec<Changed>,
    pub gaps: Vec<Gap>,
}

fn asset_arn(kind: &str, name: &str, values: &serde_json::Map<String, Value>) -> String {
    if let Some(a) = values.get("arn").and_then(Value::as_str) {
        if !a.is_empty() {
            return a.to_string();
        }
    }
    match kind {
        "aws_s3_bucket" => format!("arn:aws:s3:::{name}"),
        "aws_secretsmanager_secret" => format!("arn:aws:secretsmanager:us-east-1:111122223333:secret:{name}"),
        _ => format!("arn:aws:dynamodb:us-east-1:111122223333:table/{name}"),
    }
}

fn grant(side: &mut Side, gaps: &mut Vec<Gap>, key: &str, role: &str, document: Option<&Value>, source: &str) {
    let null = Value::Null;
    match iam::statements(document.unwrap_or(&null), source) {
        Ok(sts) => side.grants.entry(role.to_string()).or_default().extend(sts),
        Err(e) => {
            if key == "after" {
                let short: String = e.chars().take(80).collect();
                gaps.push(Gap { role: role.to_string(), source: source.to_string(), why: format!("policy could not be read ({short})") });
            }
        }
    }
}

fn side(rows: &[Value], key: &str, live: &Value, gaps: &mut Vec<Gap>) -> Result<Side, String> {
    let mut side = Side::default();
    let mut policies: BTreeMap<String, (String, Value)> = BTreeMap::new();
    for r in rows {
        let t = r.get("type").and_then(Value::as_str).unwrap_or("");
        let change = r.get("change");
        let v = change.and_then(|c| c.get(key));
        if t == "aws_iam_policy" {
            if let Some(v) = v.filter(|v| v.is_object()) {
                let pkey = v
                    .get("arn")
                    .and_then(Value::as_str)
                    .filter(|s| !s.is_empty())
                    .or_else(|| v.get("name").and_then(Value::as_str))
                    .unwrap_or("")
                    .to_string();
                let addr = r.get("address").and_then(Value::as_str).unwrap_or("").to_string();
                let pol = v.get("policy").cloned().unwrap_or(Value::Null);
                policies.insert(pkey, (addr, pol));
            }
        }
    }

    for r in rows {
        let change = r.get("change");
        let v = change.and_then(|c| c.get(key));
        let t = r.get("type").and_then(Value::as_str).unwrap_or("");
        let address = r.get("address").and_then(Value::as_str).unwrap_or("");
        if key == "after" && is_iam_type(t) {
            let unknown = change.and_then(|c| c.get("after_unknown")).and_then(|u| u.get("policy")).map(truthy).unwrap_or(false);
            if unknown {
                let role = v.and_then(|v| v.get("role")).and_then(Value::as_str).unwrap_or("?");
                gaps.push(Gap { role: role.to_string(), source: address.to_string(), why: "policy is only known after apply".to_string() });
                continue;
            }
        }
        let Some(v) = v else { continue };
        if !v.is_object() && truthy(v) {
            let typed = service_type(t).is_some() || data_field(t).is_some() || t == "aws_iam_role_policy" || t == "aws_iam_role_policy_attachment";
            if typed {
                return Err("resource change value is not an object".to_string());
            }
            continue;
        }
        if !truthy(v) {
            continue;
        }
        if let Some((name_key, role_key)) = service_type(t) {
            let role = v
                .get(role_key)
                .and_then(Value::as_str)
                .unwrap_or("")
                .rsplit('/')
                .next()
                .unwrap_or("")
                .to_string();
            let name = v.get(name_key).and_then(Value::as_str).map(str::to_string).unwrap_or_else(|| address.to_string());
            let public = v.get("tags").and_then(|tg| tg.get("exposure")).and_then(Value::as_str) == Some("public");
            side.services.insert(name.clone(), Service { address: address.to_string(), name, role, public });
        } else if let Some(field) = data_field(t) {
            let name = v.get(field).and_then(Value::as_str).map(str::to_string).unwrap_or_else(|| address.to_string());
            let arn = asset_arn(t, &name, v.as_object().unwrap());
            let data_class = v.get("tags").and_then(|tg| tg.get("data_class")).and_then(Value::as_str).unwrap_or("").to_string();
            side.assets.insert(name.clone(), Asset { address: address.to_string(), name, kind: t.to_string(), arn, data_class });
        } else if t == "aws_iam_role_policy" {
            let role = v.get("role").and_then(Value::as_str).unwrap_or("?");
            grant(&mut side, gaps, key, role, v.get("policy"), address);
        } else if t == "aws_iam_role_policy_attachment" {
            let role = v.get("role").and_then(Value::as_str).unwrap_or("?");
            let arn = v.get("policy_arn").and_then(Value::as_str).unwrap_or("");
            if let Some((paddr, pdoc)) = policies.get(arn) {
                grant(&mut side, gaps, key, role, Some(pdoc), &format!("{paddr} via {address}"));
            } else if let Some(pdoc) = live.get("policies").and_then(|p| p.get(arn)) {
                let short = arn.rsplit('/').next().unwrap_or("");
                grant(&mut side, gaps, key, role, Some(pdoc), &format!("live policy {short} via {address}"));
            } else if key == "after" {
                gaps.push(Gap {
                    role: role.to_string(),
                    source: address.to_string(),
                    why: format!("attached policy {arn} is not in the plan and was not read from the account"),
                });
            }
        }
    }

    // Policies attached outside Terraform exist before and after: the plan alone never shows them.
    if let Some(roles) = live.get("roles").and_then(Value::as_object) {
        for (role, info) in roles {
            if let Some(err) = info.get("error").and_then(Value::as_str).filter(|e| !e.is_empty()) {
                if key == "after" {
                    let call = info.get("call").and_then(Value::as_str).unwrap_or("iam:ListAttachedRolePolicies");
                    gaps.push(Gap { role: role.clone(), source: call.to_string(), why: err.to_string() });
                }
                continue;
            }
            if let Some(att) = info.get("attached").and_then(Value::as_array) {
                for p in att {
                    let name = p.get("name").and_then(Value::as_str).unwrap_or("");
                    let source = format!("live account: {name} (attached outside Terraform)");
                    grant(&mut side, gaps, key, role, p.get("document"), &source);
                }
            }
            if info.get("truncated").map(truthy).unwrap_or(false) && key == "after" {
                let call = info.get("call").and_then(Value::as_str).unwrap_or("iam:ListAttachedRolePolicies");
                gaps.push(Gap { role: role.clone(), source: call.to_string(), why: "response was truncated and the next page was not read".to_string() });
            }
        }
    }
    Ok(side)
}

pub fn build(plan: &Value, live: Option<&Value>) -> Result<Graph, String> {
    let none = Value::Null;
    let live = live.unwrap_or(&none);
    let rows = plan
        .get("resource_changes")
        .and_then(Value::as_array)
        .filter(|a| !a.is_empty())
        .ok_or("expected the output of `terraform show -json plan.out`, with a resource_changes list")?;
    for r in rows {
        let ok = r
            .as_object()
            .map(|o| o.contains_key("address") && o.contains_key("type") && o.get("change").map(Value::is_object).unwrap_or(false))
            .unwrap_or(false);
        if !ok {
            return Err("every resource change needs address, type and change".to_string());
        }
    }
    let mut gaps: Vec<Gap> = Vec::new();
    let before = side(rows, "before", live, &mut gaps)?;
    let after = side(rows, "after", live, &mut gaps)?;
    let mut changed = Vec::new();
    for r in rows {
        let c = &r["change"];
        let actions: Vec<String> = match c.get("actions").and_then(Value::as_array) {
            Some(a) => a.iter().filter_map(|x| x.as_str().map(str::to_string)).collect(),
            None => vec!["no-op".to_string()],
        };
        if actions == ["no-op"] || actions == ["read"] {
            continue;
        }
        changed.push(Changed {
            address: r["address"].as_str().unwrap_or("").to_string(),
            kind: r["type"].as_str().unwrap_or("").to_string(),
            actions,
            before: c.get("before").cloned().unwrap_or(Value::Null),
            after: c.get("after").cloned().unwrap_or(Value::Null),
        });
    }
    Ok(Graph { before, after, changed, gaps })
}
