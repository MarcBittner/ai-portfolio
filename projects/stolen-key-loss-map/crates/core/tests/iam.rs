use lossmap_core::iam::{may_enter, who_can_sign, Access};
use lossmap_core::plan::Plan;
use serde_json::{json, Value};

const KEY: &str = "arn:aws:kms:eu-central-1:111122223333:key/k1";

fn role_arn(name: &str) -> String {
    format!("arn:aws:iam::111122223333:role/{name}")
}

fn policy(statements: Value) -> String {
    json!({"Version": "2012-10-17", "Statement": statements}).to_string()
}

fn role(name: &str, trust: Value) -> Value {
    json!({"mode": "managed", "type": "aws_iam_role", "address": format!("aws_iam_role.{name}"),
           "values": {"name": name, "arn": role_arn(name), "assume_role_policy": policy(trust)}})
}

fn inline(role: &str, statements: Value) -> Value {
    json!({"mode": "managed", "type": "aws_iam_role_policy", "address": format!("aws_iam_role_policy.{role}"),
           "values": {"name": "p", "role": role, "policy": policy(statements)}})
}

fn key(statements: Value) -> Value {
    json!({"mode": "managed", "type": "aws_kms_key", "address": "aws_kms_key.k1",
           "values": {"key_id": "k1", "arn": KEY, "policy": policy(statements)}})
}

fn plan(resources: Vec<Value>) -> Plan {
    Plan::parse(&json!({"planned_values": {"root_module": {"resources": resources}}}).to_string()).unwrap()
}

fn account_decides() -> Value {
    json!([{"Effect": "Allow", "Action": "kms:*", "Resource": "*", "Principal": {"AWS": "arn:aws:iam::111122223333:root"}}])
}

fn service() -> Value {
    json!([{"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "ec2.amazonaws.com"}}])
}

fn signers(a: &Access) -> Vec<String> {
    a.signers.get("aws_kms_key.k1").map(|m| m.keys().cloned().collect()).unwrap_or_default()
}

fn allow(action: &str, resource: &str) -> Value {
    json!({"Effect": "Allow", "Action": action, "Resource": resource})
}

#[test]
fn an_explicit_deny_wins() {
    let deny = json!({"Effect": "Deny", "Action": "kms:Sign", "Resource": KEY});
    let with = |extra: Vec<Value>| who_can_sign(&plan(vec![key(account_decides()), role("a", service()), inline("a", json!([vec![allow("kms:Sign", "*")], extra].concat()))]));
    assert_eq!(signers(&with(vec![])), ["a"]);
    assert!(signers(&with(vec![deny])).is_empty());

    let in_key = json!([account_decides()[0], {"Effect": "Deny", "Action": "kms:Sign", "Resource": "*", "Principal": {"AWS": role_arn("a")}}]);
    let a = who_can_sign(&plan(vec![key(in_key), role("a", service()), inline("a", json!([allow("kms:Sign", "*")]))]));
    assert!(signers(&a).is_empty());
}

#[test]
fn an_iam_policy_counts_only_if_the_key_policy_lets_the_account_decide() {
    let named = json!([{"Effect": "Allow", "Action": "kms:Sign", "Resource": "*", "Principal": {"AWS": role_arn("b")}}]);
    let a = who_can_sign(&plan(vec![key(named), role("a", service()), role("b", service()), inline("a", json!([allow("kms:*", "*")]))]));
    assert_eq!(signers(&a), ["b"]);
}

#[test]
fn every_way_around_is_followed() {
    let victim = || vec![key(account_decides()), role("signer", service()), inline("signer", json!([allow("kms:Sign", KEY)]))];
    let target = role_arn("signer");
    let ways = [
        json!([allow("kms:CreateGrant", KEY)]),
        json!([allow("kms:PutKeyPolicy", KEY)]),
        json!([allow("iam:PutRolePolicy", &role_arn("a"))]),
        json!([allow("iam:AttachRolePolicy", "*")]),
        json!([allow("iam:UpdateAssumeRolePolicy", &target)]),
        json!([allow("iam:PassRole", &target), allow("ec2:RunInstances", "*")]),
    ];
    for way in ways {
        let a = who_can_sign(&plan([victim(), vec![role("a", service()), inline("a", way.clone())]].concat()));
        assert_eq!(signers(&a), ["a", "signer"], "{way}");
    }
    let harmless = [json!([allow("iam:PassRole", &target)]), json!([allow("kms:DescribeKey", KEY)]), json!([allow("sts:AssumeRole", &target)])];
    for no_way in harmless {
        let a = who_can_sign(&plan([victim(), vec![role("a", service()), inline("a", no_way.clone())]].concat()));
        assert_eq!(signers(&a), ["signer"], "{no_way}");
    }
}

#[test]
fn a_chain_of_roles_is_followed() {
    let trusts = |who: &str| json!([{"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"AWS": role_arn(who)}}]);
    let a = who_can_sign(&plan(vec![
        key(account_decides()), role("a", service()), role("b", trusts("a")), role("c", trusts("b")), inline("c", json!([allow("kms:Sign", KEY)])),
    ]));
    assert_eq!(signers(&a), ["a", "b", "c"]);
    assert_eq!(a.signers["aws_kms_key.k1"]["a"], ["may become b, may become c, may sign"]);
}

fn github(conditions: Value) -> Plan {
    let trust = json!([{"Effect": "Allow", "Action": "sts:AssumeRoleWithWebIdentity", "Condition": conditions,
        "Principal": {"Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"}}]);
    plan(vec![key(account_decides()), role("ci", trust), inline("ci", json!([allow("kms:Sign", KEY)]))])
}

#[test]
fn a_trust_policy_that_names_a_repository_or_branch_is_respected() {
    let aud = "sts.amazonaws.com";
    let branch = github(json!({"StringEquals": {"token.actions.githubusercontent.com:sub": "repo:example/app:ref:refs/heads/main",
        "token.actions.githubusercontent.com:aud": aud}}));
    assert!(may_enter(&branch, "ci", aud, "repo:example/app:ref:refs/heads/main"));
    assert!(!may_enter(&branch, "ci", aud, "repo:example/app:ref:refs/heads/agent-1"));
    assert!(!may_enter(&branch, "ci", "other", "repo:example/app:ref:refs/heads/main"));
    let a = who_can_sign(&branch);
    assert_eq!(a.outside["ci"], ["repo:example/app:ref:refs/heads/main"]);
    assert!(a.open_keys.is_empty() && a.read_as_allowed.is_empty());

    let repo = github(json!({"StringLike": {"token.actions.githubusercontent.com:sub": "repo:example/app:*"}}));
    assert!(may_enter(&repo, "ci", aud, "repo:example/app:pull_request"));
    assert!(!may_enter(&repo, "ci", aud, "repo:other/app:pull_request"));
    assert!(who_can_sign(&repo).open_keys.is_empty());

    let anyone = who_can_sign(&github(json!({"StringEquals": {"token.actions.githubusercontent.com:aud": aud}})));
    assert_eq!(anyone.open_keys.len(), 1, "no repository named: anybody can sign");
}

#[test]
fn an_unknown_condition_is_read_as_allowed_and_listed() {
    let when = json!({"Bool": {"aws:MultiFactorAuthPresent": "true"}});
    let mut allowed = allow("kms:Sign", KEY);
    allowed["Condition"] = when.clone();
    let mut denied = json!({"Effect": "Deny", "Action": "kms:Sign", "Resource": "*"});
    denied["Condition"] = when;
    let a = who_can_sign(&plan(vec![key(account_decides()), role("a", service()), inline("a", json!([allowed, denied]))]));
    assert_eq!(signers(&a), ["a"]);
    assert!(a.read_as_allowed.iter().any(|n| n.contains("aws:MultiFactorAuthPresent")), "{:?}", a.read_as_allowed);
}

#[test]
fn a_policy_known_only_after_apply_is_read_as_allowed() {
    let mut p = json!({"planned_values": {"root_module": {"resources": [key(account_decides()), role("a", service()),
        {"mode": "managed", "type": "aws_iam_role_policy", "address": "aws_iam_role_policy.a", "values": {"name": "p", "role": "a"}}]}}});
    p["resource_changes"] = json!([{"address": "aws_iam_role_policy.a", "change": {"after_unknown": {"policy": true}}}]);
    let a = who_can_sign(&Plan::parse(&p.to_string()).unwrap());
    assert_eq!(signers(&a), ["a"]);
    assert_eq!(a.read_as_allowed.len(), 1);
}

#[test]
fn a_grant_counts_and_one_for_an_unknown_key_counts_for_every_key() {
    let grant = |key_id: &str, operation: &str| json!({"mode": "managed", "type": "aws_kms_grant", "address": "aws_kms_grant.g",
        "values": {"key_id": key_id, "grantee_principal": role_arn("a"), "operations": [operation]}});
    let with = |g: Value| who_can_sign(&plan(vec![key(json!([])), role("a", service()), g]));
    assert_eq!(signers(&with(grant("k1", "Sign"))), ["a"]);
    assert!(signers(&with(grant("k1", "DescribeKey"))).is_empty());
    let a = with(grant("another-state", "Sign"));
    assert_eq!(signers(&a), ["a"]);
    assert!(a.read_as_allowed.iter().any(|n| n.contains("aws_kms_grant.g")), "{:?}", a.read_as_allowed);
}

#[test]
fn a_kind_of_resource_that_is_not_read_is_named() {
    let group = json!({"mode": "managed", "type": "aws_iam_group_policy", "address": "aws_iam_group_policy.staff",
                       "values": {"group": "staff", "policy": policy(json!([allow("kms:Sign", "*")]))}});
    let all_but_one = json!([{"Sid": "OnlyOne", "Effect": "Deny", "Action": "kms:Sign", "Resource": "*", "NotPrincipal": {"AWS": role_arn("one")}}]);
    let notes = who_can_sign(&plan(vec![group, key(all_but_one), role("a", service())])).read_as_allowed;
    assert!(notes.iter().any(|n| n.contains("aws_iam_group_policy.staff")), "{notes:?}");
    assert!(notes.iter().any(|n| n.contains("OnlyOne") && n.contains("NotPrincipal")), "{notes:?}");
}
