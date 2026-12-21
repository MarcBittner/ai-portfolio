//! What each running service can do after the change that it could not do before, with the chain that proves it.

use std::collections::{BTreeMap, HashMap};

use serde_json::{json, Value};

use crate::audit::AuditLog;
use crate::graph::{self, Asset, Service, Side};
use crate::guard;
use crate::iam::{self, Statement};
use crate::narrate::Narration;

pub const SENSITIVE: [&str; 3] = ["pii", "secret", "payment"];
pub const ESCALATE: [&str; 4] = ["iam:AttachRolePolicy", "iam:PutRolePolicy", "iam:CreatePolicyVersion", "iam:UpdateAssumeRolePolicy"];
pub const ADMIN_ROLE: &str = "arn:aws:iam::111122223333:role/org-admin";
pub const ANY_FUNCTION: &str = "arn:aws:lambda:us-east-1:111122223333:function:new-function";

fn reads(kind: &str) -> Option<(&'static str, &'static str)> {
    match kind {
        "aws_s3_bucket" => Some(("s3:GetObject", "/sample-key")),
        "aws_secretsmanager_secret" => Some(("secretsmanager:GetSecretValue", "")),
        "aws_dynamodb_table" => Some(("dynamodb:GetItem", "")),
        _ => None,
    }
}

fn destroys(kind: &str) -> Option<(&'static str, &'static str)> {
    match kind {
        "aws_s3_bucket" => Some(("s3:DeleteObject", "/sample-key")),
        "aws_secretsmanager_secret" => Some(("secretsmanager:DeleteSecret", "")),
        "aws_dynamodb_table" => Some(("dynamodb:DeleteTable", "")),
        _ => None,
    }
}

#[derive(Clone, Debug)]
pub struct Evidence {
    pub id: String,
    pub kind: String,
    pub label: String,
    pub body: String,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Verdict {
    pub decision: String,
    pub label: String,
    pub why: String,
}

#[derive(Clone, Debug)]
pub struct Review {
    pub id: String,
    pub title: String,
    pub changed: Vec<Value>,
    pub services: Vec<Value>,
    pub findings: Vec<Value>,
    pub gaps: Vec<Value>,
    pub verdict: Verdict,
    pub action_status: String,
    pub evidence: Vec<Evidence>,
    pub notes: Vec<String>,
    pub narration: Option<Narration>,
    pub audit: AuditLog,
}

pub fn s(v: &Value) -> &str {
    v.as_str().unwrap_or("")
}

pub fn view(rev: &Review) -> Value {
    let mut ev_map = serde_json::Map::new();
    for e in &rev.evidence {
        ev_map.insert(e.id.clone(), json!({"id": e.id, "kind": e.kind, "label": e.label, "body": e.body}));
    }
    json!({
        "id": rev.id,
        "title": rev.title,
        "changed": rev.changed,
        "services": rev.services,
        "findings": rev.findings,
        "gaps": rev.gaps,
        "verdict": {"decision": rev.verdict.decision, "label": rev.verdict.label, "why": rev.verdict.why},
        "action": {"status": rev.action_status},
        "notes": rev.notes,
        "narration": rev.narration.as_ref().map(|n| json!({"text": n.text, "source": n.source, "tier": n.tier, "label": n.label})),
        "evidence": Value::Object(ev_map),
        "audit": rev.audit.entries,
        "audit_intact": rev.audit.verify(),
    })
}

#[derive(Default)]
struct Ev {
    list: Vec<Evidence>,
    idx: HashMap<(String, String), String>,
}

impl Ev {
    fn add(&mut self, kind: &str, label: &str, body: Value) -> String {
        let key = (kind.to_string(), label.to_string());
        if let Some(id) = self.idx.get(&key) {
            return id.clone();
        }
        let id = format!("E{}", self.list.len() + 1);
        let text = match body {
            Value::String(s) => s,
            other => serde_json::to_string_pretty(&other).unwrap_or_default(),
        };
        self.list.push(Evidence { id: id.clone(), kind: kind.to_string(), label: label.to_string(), body: text });
        self.idx.insert(key, id.clone());
        id
    }
}

struct Cap {
    kind: &'static str,
    action: String,
    arn: String,
    asset: Option<Asset>,
    statement: Statement,
}

fn capabilities(side: &Side, svc: &Service) -> BTreeMap<String, Cap> {
    let empty: Vec<Statement> = Vec::new();
    let sts: &[Statement] = side.grants.get(&svc.role).unwrap_or(&empty);
    let mut found: BTreeMap<String, Cap> = BTreeMap::new();
    for a in side.assets.values() {
        if !SENSITIVE.contains(&a.data_class.as_str()) {
            continue;
        }
        for (kind, table) in [("read", reads(&a.kind)), ("destroy", destroys(&a.kind))] {
            if let Some((action, suffix)) = table {
                let arn = format!("{}{suffix}", a.arn);
                if let Some(st) = iam::allowed(sts, action, &arn) {
                    found.insert(
                        format!("{kind}:{}", a.name),
                        Cap { kind, action: action.to_string(), arn, asset: Some(a.clone()), statement: st },
                    );
                }
            }
        }
    }
    for action in ESCALATE {
        if let Some(st) = iam::allowed(sts, action, ADMIN_ROLE) {
            found.insert(
                "escalate:iam-write".to_string(),
                Cap { kind: "escalate", action: action.to_string(), arn: ADMIN_ROLE.to_string(), asset: None, statement: st },
            );
            break;
        }
    }
    if let Some(passing) = iam::allowed(sts, "iam:PassRole", ADMIN_ROLE) {
        if iam::allowed(sts, "lambda:CreateFunction", ANY_FUNCTION).is_some() {
            found.insert(
                "escalate:passrole".to_string(),
                Cap { kind: "escalate", action: "iam:PassRole + lambda:CreateFunction".to_string(), arn: ADMIN_ROLE.to_string(), asset: None, statement: passing },
            );
        }
    }
    found
}

fn severity(cap: &Cap, svc: &Service) -> &'static str {
    if cap.kind == "escalate" || cap.kind == "destroy" || svc.public {
        "critical"
    } else {
        "high"
    }
}

fn finding_title(cap: &Cap, svc: &Service) -> String {
    let who = format!("{}{}", if svc.public { "Internet-facing " } else { "" }, svc.name);
    if cap.kind == "escalate" {
        return format!("{who} can now make itself an administrator ({})", cap.action);
    }
    let verb = if cap.kind == "read" { "read" } else { "delete" };
    let a = cap.asset.as_ref().expect("read and destroy findings name an asset");
    format!("{who} can now {verb} {} ({} data)", a.name, a.data_class)
}

pub fn review(plan: &Value, live: Option<&Value>, review_id: &str, title: &str) -> Result<Review, String> {
    let g = graph::build(plan, live)?;
    let mut ev = Ev::default();

    let changed_addresses: Vec<&str> = g.changed.iter().map(|c| c.address.as_str()).collect();
    let mut notes = Vec::new();
    for c in &g.changed {
        let after_val = if c.after.is_null() { json!({}) } else { c.after.clone() };
        let text = serde_json::to_string(&after_val).unwrap_or_default();
        if let Some(reason) = guard::scan(&text) {
            notes.push(format!("{}: {}. Treated as data; it changes nothing.", c.address, reason));
        }
    }

    let mut findings: Vec<Value> = Vec::new();
    let mut services: Vec<Value> = Vec::new();
    for (name, svc) in &g.after.services {
        let old = g.before.services.get(name);
        let had = old.map(|o| capabilities(&g.before, o)).unwrap_or_default();
        let has = capabilities(&g.after, svc);
        let gained: Vec<String> = has.keys().filter(|k| !had.contains_key(*k)).cloned().collect();
        let blind = g.gaps.iter().any(|x| x.role == svc.role || x.role == "?");
        services.push(json!({
            "name": name,
            "role": svc.role,
            "public": svc.public,
            "address": svc.address,
            "before": had.keys().cloned().collect::<Vec<_>>(),
            "after": has.keys().cloned().collect::<Vec<_>>(),
            "gained": gained,
            "unverified": blind,
        }));
        for key in &gained {
            let cap = &has[key];
            let st = &cap.statement;
            let source_address = st.source.split(" via ").next().unwrap_or("");
            let mut chain = Vec::new();
            chain.push(json!({
                "step": format!("{} runs as role {}", svc.address, svc.role),
                "evidence": ev.add("service", &svc.address, json!({"service": name, "runs_as": svc.role, "internet_facing": svc.public})),
            }));
            chain.push(json!({
                "step": format!("{} gets a policy from {}", svc.role, st.source),
                "evidence": ev.add("policy", &st.source, json!({
                    "source": st.source, "effect": st.effect, "actions": &st.actions,
                    "resources": &st.resources, "has_condition": st.conditional
                })),
            }));
            chain.push(json!({
                "step": format!("that statement allows {} on {}, and no Deny covers it", cap.action, cap.arn),
                "evidence": ev.add("statement", &format!("{}: {}", st.source, cap.action), json!({
                    "checked_action": cap.action, "checked_arn": cap.arn,
                    "matched_actions": &st.actions, "matched_resources": &st.resources
                })),
            }));
            if let Some(a) = &cap.asset {
                chain.push(json!({
                    "step": format!("{} is tagged data_class={}", a.name, a.data_class),
                    "evidence": ev.add("asset", &a.address, json!({"arn": a.arn, "data_class": a.data_class})),
                }));
            }
            let changed_here = changed_addresses.contains(&source_address)
                || st.source.split(" via ").any(|x| changed_addresses.contains(&x));
            findings.push(json!({
                "severity": severity(cap, svc),
                "service": name,
                "capability": key,
                "title": finding_title(cap, svc),
                "chain": chain,
                "changed_here": changed_here,
                "public": svc.public,
            }));
        }
    }
    findings.sort_by(|a, b| {
        let oa = if a["severity"] == "critical" { 0 } else { 1 };
        let ob = if b["severity"] == "critical" { 0 } else { 1 };
        (oa, s(&a["service"]).to_string(), s(&a["capability"]).to_string())
            .cmp(&(ob, s(&b["service"]).to_string(), s(&b["capability"]).to_string()))
    });

    let roles: Vec<&str> = g.after.services.values().map(|x| x.role.as_str()).collect();
    let mut gaps = Vec::new();
    for x in &g.gaps {
        if roles.contains(&x.role.as_str()) || x.role == "?" {
            let evidence = ev.add("gap", &format!("{} ({})", x.source, x.role), json!({"role": x.role, "source": x.source, "why": x.why}));
            gaps.push(json!({"role": x.role, "source": x.source, "why": x.why, "evidence": evidence}));
        }
    }

    let critical = findings.iter().filter(|f| f["severity"] == "critical").count();
    let (decision, why) = if critical > 0 {
        ("block", format!("{critical} critical finding(s)"))
    } else if !gaps.is_empty() {
        ("incomplete", "part of the account could not be read, so no pass is given".to_string())
    } else if !findings.is_empty() {
        ("approval", format!("{} new path(s) to sensitive data", findings.len()))
    } else {
        ("pass", "no service gains a path to sensitive data or to administrator".to_string())
    };
    let label = match decision {
        "block" => "Block",
        "approval" => "Needs an owner's approval",
        "incomplete" => "Cannot verify",
        _ => "Pass",
    };
    let status = match decision {
        "block" => "blocked",
        "incomplete" => "waiting_for_access",
        "approval" => "awaiting_approval",
        _ => "mergeable",
    };

    let mut audit = AuditLog::default();
    audit.add("reviewer", "review_run", json!({"verdict": decision, "findings": findings.len(), "gaps": gaps.len()}));

    let changed: Vec<Value> = g
        .changed
        .iter()
        .map(|c| json!({"address": c.address, "type": c.kind, "actions": c.actions, "before": c.before, "after": c.after}))
        .collect();

    Ok(Review {
        id: review_id.to_string(),
        title: title.to_string(),
        changed,
        services,
        findings,
        gaps,
        verdict: Verdict { decision: decision.to_string(), label: label.to_string(), why },
        action_status: status.to_string(),
        evidence: ev.list,
        notes,
        narration: None,
        audit,
    })
}
