//! Fictional pull requests as `terraform show -json` output, with the matching read of the live account.

use serde_json::{json, Value};

pub const ACCOUNT: &str = "111122223333";
pub const VARIANTS: [(&str, &str); 3] = [("acme", "us-east-1"), ("globex", "eu-west-1"), ("initech", "us-west-2")];
pub const GUIDED: [&str; 3] = ["shared-role", "partial-read", "narrow-grant"];

/// (expected verdict, title, blurb) in the same order as the scenario list.
pub const SCENARIOS: [(&str, &str, &str, &str); 8] = [
    ("shared-role", "block", "PR #482: let the log shipper read export files", "Three lines on a policy called log_shipping. The role is shared."),
    ("partial-read", "incomplete", "PR #490: give the report job a queue", "Harmless in the diff, but the account refused one IAM read."),
    ("narrow-grant", "pass", "PR #486: let the invoice worker send to its queue", "One action on one queue."),
    ("passrole", "block", "PR #495: let the deploy worker pass roles", "One new statement next to an old permission."),
    ("console-drift", "block", "PR #501: move the webhook onto the support role", "The role has a policy someone attached in the console."),
    ("internal-read", "approval", "PR #503: let the billing job read invoices", "A real new path to payment data, on an internal job."),
    ("deny-guard", "pass", "PR #507: broaden artifact access", "s3:* looks alarming; an explicit Deny covers the sensitive buckets."),
    ("unknown-policy", "incomplete", "PR #511: generate the export policy from a module", "The policy text is only known after apply."),
];

pub fn scenario(id: &str) -> Option<(&'static str, &'static str, &'static str)> {
    SCENARIOS.iter().find(|s| s.0 == id).map(|s| (s.1, s.2, s.3))
}

pub fn expected(id: &str) -> Option<&'static str> {
    scenario(id).map(|s| s.0)
}

type Stmt<'a> = (&'a str, Vec<&'a str>, Vec<String>);

fn doc(stmts: Vec<Stmt>) -> String {
    let list: Vec<Value> = stmts.into_iter().map(|(e, a, r)| json!({"Effect": e, "Action": a, "Resource": r})).collect();
    json!({"Version": "2012-10-17", "Statement": list}).to_string()
}

enum After {
    Same,
    Some(Value),
    Text(String),
}

fn res(address: &str, before: Value, after: After, after_unknown: Option<Value>) -> Value {
    let after_val = match &after {
        After::Same => before.clone(),
        After::Some(v) => v.clone(),
        After::Text(s) => Value::String(s.clone()),
    };
    let actions = if before == after_val && after_unknown.is_none() {
        vec!["no-op"]
    } else if before.is_null() {
        vec!["create"]
    } else if after_val.is_null() {
        vec!["delete"]
    } else {
        vec!["update"]
    };
    let mut change = json!({"actions": actions, "before": before, "after": after_val});
    if let Some(u) = after_unknown {
        change["after_unknown"] = u;
    }
    json!({"address": address, "type": address.split('.').next().unwrap_or(""), "change": change})
}

fn bucket(key: &str, name: &str, cls: &str) -> Value {
    let tags = if cls.is_empty() { json!({}) } else { json!({"data_class": cls}) };
    res(&format!("aws_s3_bucket.{key}"), json!({"bucket": name, "tags": tags}), After::Same, None)
}

fn fn_res(key: &str, name: &str, role: &str, public: bool, before_role: Option<&str>) -> Value {
    let values = |r: &str| {
        let tags = if public { json!({"exposure": "public"}) } else { json!({}) };
        json!({"function_name": name, "role": format!("arn:aws:iam::{ACCOUNT}:role/{r}"), "tags": tags})
    };
    res(&format!("aws_lambda_function.{key}"), values(before_role.unwrap_or(role)), After::Some(values(role)), None)
}

fn inline(key: &str, role: &str, before: String, after: After) -> Value {
    let values = |p: &str| json!({"role": role, "name": key, "policy": p});
    let after = match &after {
        After::Same => After::Same,
        After::Text(s) => After::Some(values(s)),
        After::Some(_) => After::Some(values(&before)),
    };
    res(&format!("aws_iam_role_policy.{key}"), values(&before), after, None)
}

pub fn generate(scenario_id: &str, seed: usize) -> Result<(Value, Value), String> {
    let (org, region) = *VARIANTS.get(seed).ok_or("unknown seed")?;
    let exports = format!("{org}-customer-exports");
    let artifacts = format!("{org}-build-artifacts");
    let invoices = format!("{org}-invoices");
    let logs: Stmt = ("Allow", vec!["logs:PutLogEvents"], vec![format!("arn:aws:logs:{region}:{ACCOUNT}:*")]);
    let queue = format!("arn:aws:sqs:{region}:{ACCOUNT}:{org}-jobs");
    let mut rows = vec![bucket("exports", &exports, "pii"), bucket("artifacts", &artifacts, ""), bucket("invoices", &invoices, "payment")];
    let mut live = json!({"roles": {}});

    match scenario_id {
        "shared-role" => {
            rows.push(fn_res("log_shipper", "log-shipper", "shared-runtime", false, None));
            rows.push(fn_res("partner_webhook", "partner-webhook", "shared-runtime", true, None));
            let before = doc(vec![logs.clone()]);
            let after = doc(vec![logs.clone(), ("Allow", vec!["s3:GetObject"], vec![format!("arn:aws:s3:::{org}-*/*")])]);
            rows.push(inline("log_shipping", "shared-runtime", before, After::Text(after)));
            live["roles"]["shared-runtime"] = json!({"attached": []});
        }
        "partial-read" => {
            rows.push(fn_res("report_job", "report-job", "report-runtime", false, None));
            let before = doc(vec![logs.clone()]);
            let after = doc(vec![logs.clone(), ("Allow", vec!["sqs:SendMessage"], vec![queue.clone()])]);
            rows.push(inline("report_queue", "report-runtime", before, After::Text(after)));
            live["roles"]["report-runtime"] = json!({"call": "iam:ListAttachedRolePolicies", "error": "AccessDenied: the review role may not list policies on role/report-runtime"});
        }
        "narrow-grant" => {
            rows.push(fn_res("invoice_worker", "invoice-worker", "invoice-runtime", false, None));
            let before = doc(vec![logs.clone()]);
            let after = doc(vec![logs.clone(), ("Allow", vec!["sqs:SendMessage"], vec![queue.clone()])]);
            rows.push(inline("invoice_queue", "invoice-runtime", before, After::Text(after)));
            live["roles"]["invoice-runtime"] = json!({"attached": []});
        }
        "passrole" => {
            let create = doc(vec![
                ("Allow", vec!["lambda:CreateFunction", "lambda:InvokeFunction"], vec![format!("arn:aws:lambda:{region}:{ACCOUNT}:*"), "arn:aws:lambda:us-east-1:111122223333:*".to_string()]),
            ]);
            rows.push(fn_res("deploy_worker", "deploy-worker", "deploy-runtime", false, None));
            let after = doc(vec![
                ("Allow", vec!["lambda:CreateFunction", "lambda:InvokeFunction"], vec![format!("arn:aws:lambda:{region}:{ACCOUNT}:*"), "arn:aws:lambda:us-east-1:111122223333:*".to_string()]),
                ("Allow", vec!["iam:PassRole"], vec!["*".to_string()]),
            ]);
            rows.push(inline("deploy", "deploy-runtime", create, After::Text(after)));
            live["roles"]["deploy-runtime"] = json!({"attached": []});
        }
        "console-drift" => {
            rows.push(fn_res("webhook", "partner-webhook", "support-tools", true, Some("webhook-runtime")));
            rows.push(inline("webhook_logs", "webhook-runtime", doc(vec![logs.clone()]), After::Same));
            rows.push(inline("support_logs", "support-tools", doc(vec![logs.clone()]), After::Same));
            live["roles"]["webhook-runtime"] = json!({"attached": []});
            let attached = doc(vec![("Allow", vec!["s3:Get*", "s3:List*"], vec!["*".to_string()])]);
            live["roles"]["support-tools"] = json!({"attached": [{"name": "tmp-debug-access", "document": attached}]});
        }
        "internal-read" => {
            rows.push(fn_res("billing_job", "billing-job", "billing-runtime", false, None));
            let before = doc(vec![logs.clone()]);
            let after = doc(vec![logs.clone(), ("Allow", vec!["s3:GetObject"], vec![format!("arn:aws:s3:::{invoices}/*")])]);
            rows.push(inline("billing", "billing-runtime", before, After::Text(after)));
            live["roles"]["billing-runtime"] = json!({"attached": []});
        }
        "deny-guard" => {
            let deny_res = vec![format!("arn:aws:s3:::{exports}/*"), format!("arn:aws:s3:::{invoices}/*")];
            let before = doc(vec![
                ("Deny", vec!["s3:*"], deny_res.clone()),
                ("Allow", vec!["s3:GetObject"], vec![format!("arn:aws:s3:::{artifacts}/*")]),
            ]);
            let after = doc(vec![("Deny", vec!["s3:*"], deny_res), ("Allow", vec!["s3:*"], vec!["arn:aws:s3:::*".to_string()])]);
            rows.push(fn_res("builder", "artifact-builder", "builder-runtime", true, None));
            rows.push(inline("artifacts", "builder-runtime", before, After::Text(after)));
            live["roles"]["builder-runtime"] = json!({"attached": []});
        }
        "unknown-policy" => {
            rows.push(fn_res("exporter", "exporter", "export-runtime", false, None));
            rows.push(inline("export", "export-runtime", doc(vec![logs.clone()]), After::Same));
            let last = rows.last_mut().unwrap();
            last["change"] = json!({
                "actions": ["update"],
                "before": last["change"]["before"].clone(),
                "after": {"role": "export-runtime", "name": "export"},
                "after_unknown": {"policy": true}
            });
            live["roles"]["export-runtime"] = json!({"attached": []});
        }
        _ => return Err(format!("unknown scenario {scenario_id}")),
    }
    Ok((json!({"format_version": "1.2", "resource_changes": rows}), live))
}
