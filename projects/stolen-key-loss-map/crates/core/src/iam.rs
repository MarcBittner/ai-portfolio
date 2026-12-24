//! Who can really sign with a KMS key. docs/IAM.md says which parts of IAM are read and which are not.
//! Wherever something is not understood it is read as allowed, and listed.
use crate::plan::{Plan, Resource};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Debug, Clone, Default)]
pub struct Access {
    /// Key address, then the name of who can sign, then how.
    pub signers: BTreeMap<String, BTreeMap<String, Vec<String>>>,
    /// Who can take each role from outside the account.
    pub outside: BTreeMap<String, Vec<String>>,
    /// Keys that anybody on the internet could sign with.
    pub open_keys: BTreeSet<String>,
    pub read_as_allowed: BTreeSet<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Answer {
    Deny,
    Allow,
    Silent,
}

#[derive(Debug, Clone)]
struct Statement {
    allow: bool,
    actions: Vec<String>,
    not_actions: bool,
    resources: Vec<String>,
    not_resources: bool,
    principals: Vec<(String, String)>,
    not_principal: bool,
    conditions: Vec<Condition>,
    label: String,
}

#[derive(Debug, Clone)]
struct Condition {
    operator: String,
    key: String,
    values: Vec<String>,
}

#[derive(Debug, Clone)]
struct Role {
    arn: String,
    name: String,
    is_user: bool,
    trust: Vec<Statement>,
    policies: Vec<Statement>,
    attached: Vec<String>,
}

struct Key {
    address: String,
    ids: Vec<String>,
    policy: Vec<Statement>,
}

struct World {
    account_root: String,
    roles: Vec<Role>,
    keys: Vec<Key>,
    notes: BTreeSet<String>,
}

fn list(v: Option<&Value>) -> Vec<String> {
    match v {
        Some(Value::String(s)) => vec![s.clone()],
        Some(Value::Array(a)) => a.iter().map(|x| x.as_str().map_or_else(|| x.to_string(), str::to_string)).collect(),
        Some(Value::Bool(b)) => vec![b.to_string()],
        Some(Value::Number(n)) => vec![n.to_string()],
        _ => Vec::new(),
    }
}

/// `*` and `?` as in IAM. Iterative, so a hostile pattern cannot take long.
pub fn like(pattern: &str, text: &str) -> bool {
    let (p, t): (Vec<char>, Vec<char>) = (pattern.chars().collect(), text.chars().collect());
    let (mut i, mut j, mut star) = (0, 0, None);
    while j < t.len() {
        if i < p.len() && p[i] == '*' {
            star = Some((i, j));
            i += 1;
        } else if i < p.len() && (p[i] == '?' || p[i] == t[j]) {
            i += 1;
            j += 1;
        } else if let Some((si, sj)) = star {
            i = si + 1;
            j = sj + 1;
            star = Some((si, sj + 1));
        } else {
            return false;
        }
    }
    p[i..].iter().all(|c| *c == '*')
}

fn parse_policy(text: &str, label: &str, notes: &mut BTreeSet<String>) -> Vec<Statement> {
    let Ok(document) = serde_json::from_str::<Value>(text) else {
        notes.insert(format!("{label}: the policy is not JSON"));
        return vec![everything(label)];
    };
    let statements = match document.get("Statement") {
        Some(Value::Array(a)) => a.clone(),
        Some(one @ Value::Object(_)) => vec![one.clone()],
        _ => Vec::new(),
    };
    statements
        .iter()
        .map(|s| {
            let mut principals = Vec::new();
            let not_principal = s.get("NotPrincipal").is_some();
            match s.get("Principal") {
                Some(Value::String(p)) => principals.push(("AWS".to_string(), p.clone())),
                Some(Value::Object(kinds)) => {
                    for (kind, who) in kinds {
                        principals.extend(list(Some(who)).into_iter().map(|w| (kind.clone(), w)));
                    }
                }
                _ => {}
            }
            let mut conditions = Vec::new();
            for (operator, tests) in s.get("Condition").and_then(Value::as_object).into_iter().flatten() {
                for (key, values) in tests.as_object().into_iter().flatten() {
                    conditions.push(Condition { operator: operator.clone(), key: key.clone(), values: list(Some(values)) });
                }
            }
            let allow = s.get("Effect").and_then(Value::as_str) != Some("Deny");
            let label = match s.get("Sid").and_then(Value::as_str) {
                Some(sid) => format!("{label}, statement {sid}"),
                None => label.to_string(),
            };
            if not_principal && !allow {
                notes.insert(format!("{label}: a deny with NotPrincipal is not read, so it takes nothing away here"));
            }
            let not_actions = s.get("NotAction").is_some();
            let not_resources = s.get("NotResource").is_some();
            Statement {
                allow,
                actions: list(s.get(if not_actions { "NotAction" } else { "Action" })),
                not_actions,
                resources: list(s.get(if not_resources { "NotResource" } else { "Resource" })),
                not_resources,
                principals,
                not_principal,
                conditions,
                label,
            }
        })
        .collect()
}

fn everything(label: &str) -> Statement {
    Statement {
        allow: true,
        actions: vec!["*".into()],
        not_actions: false,
        resources: vec!["*".into()],
        not_resources: false,
        principals: vec![("AWS".into(), "*".into())],
        not_principal: false,
        conditions: Vec::new(),
        label: label.into(),
    }
}

impl Statement {
    fn covers(&self, action: &str, resource: Option<&[String]>) -> bool {
        let action = action.to_lowercase();
        let hit = self.actions.iter().any(|a| like(&a.to_lowercase(), &action));
        if hit == self.not_actions {
            return false;
        }
        match resource {
            None => true,
            Some(names) => names.iter().any(|n| self.resources.iter().any(|r| like(r, n))) != self.not_resources,
        }
    }

    /// A condition we cannot read makes an allow count and a deny not count: both on the side of the thief.
    fn applies(&self, known: &BTreeMap<String, String>, notes: &mut BTreeSet<String>) -> bool {
        for c in &self.conditions {
            let operator = c.operator.strip_prefix("ForAnyValue:").unwrap_or(&c.operator);
            let value = known.get(&c.key.to_lowercase());
            let met = match (operator, value) {
                ("StringEquals", Some(v)) => c.values.iter().any(|x| x == v),
                ("StringLike", Some(v)) => c.values.iter().any(|x| like(x, v)),
                _ => {
                    notes.insert(format!("{}: condition {} on {}", self.label, c.operator, c.key));
                    self.allow
                }
            };
            if !met {
                return false;
            }
        }
        true
    }
}

fn decide<'a>(
    statements: impl Iterator<Item = &'a Statement>,
    action: &str,
    resource: Option<&[String]>,
    known: &BTreeMap<String, String>,
    notes: &mut BTreeSet<String>,
) -> Answer {
    let mut answer = Answer::Silent;
    for s in statements {
        if !s.covers(action, resource) || !s.applies(known, notes) {
            continue;
        }
        if !s.allow {
            return Answer::Deny;
        }
        answer = Answer::Allow;
    }
    answer
}

/// Managed policies of AWS whose text is not in a plan but whose effect on signing is known.
fn aws_managed(arn: &str) -> Option<Vec<Statement>> {
    match arn.rsplit('/').next().unwrap_or_default() {
        "AdministratorAccess" => Some(vec![everything(arn)]),
        "ReadOnlyAccess" | "ViewOnlyAccess" | "SecurityAudit" | "AWSLambdaBasicExecutionRole" => Some(Vec::new()),
        _ => None,
    }
}

const SIGNING: [(&str, &str); 3] = [
    ("kms:Sign", "may sign"),
    ("kms:CreateGrant", "may create a grant that lets anyone sign"),
    ("kms:PutKeyPolicy", "may rewrite the key policy"),
];

/// Services that act with a role handed to them, and the call that starts such a service.
const PASS_TO: [(&str, &str); 4] = [
    ("lambda.amazonaws.com", "lambda:CreateFunction"),
    ("ec2.amazonaws.com", "ec2:RunInstances"),
    ("ecs-tasks.amazonaws.com", "ecs:RunTask"),
    ("cloudformation.amazonaws.com", "cloudformation:CreateStack"),
];

const READ: [&str; 13] = [
    "aws_iam_role",
    "aws_iam_user",
    "aws_iam_role_policy",
    "aws_iam_user_policy",
    "aws_iam_role_policy_attachment",
    "aws_iam_user_policy_attachment",
    "aws_iam_policy",
    "aws_iam_openid_connect_provider",
    "aws_iam_instance_profile",
    "aws_kms_key",
    "aws_kms_alias",
    "aws_kms_key_policy",
    "aws_kms_grant",
];

impl World {
    fn read(plan: &Plan) -> World {
        let mut notes: BTreeSet<String> = plan
            .resources
            .iter()
            .filter(|r| (r.kind.starts_with("aws_iam_") || r.kind.starts_with("aws_kms_")) && !READ.contains(&r.kind.as_str()))
            .map(|r| format!("{}: this kind of resource is not read, so look at what it allows yourself", r.address))
            .collect();
        let policy_of = |r: &Resource, field: &str, notes: &mut BTreeSet<String>| match r.text(field) {
            Some(text) => parse_policy(text, &r.address, notes),
            None if r.is_unknown(field) => {
                notes.insert(format!("{}: {field} is not known until it is applied", r.address));
                vec![everything(&r.address)]
            }
            None => Vec::new(),
        };
        let mut roles: Vec<Role> = Vec::new();
        for (kind, is_user) in [("aws_iam_role", false), ("aws_iam_user", true)] {
            for r in plan.of_kind(kind) {
                let name = r.text("name").unwrap_or(&r.address).to_string();
                let word = if is_user { "user" } else { "role" };
                let mut role = Role {
                    arn: r.text("arn").map_or_else(|| format!(":{word}{}{name}", r.text("path").unwrap_or("/")), str::to_string),
                    name,
                    is_user,
                    trust: policy_of(r, "assume_role_policy", &mut notes),
                    policies: Vec::new(),
                    attached: list(r.values.get("managed_policy_arns")),
                };
                for inline in r.values.get("inline_policy").and_then(Value::as_array).into_iter().flatten() {
                    if let Some(text) = inline.get("policy").and_then(Value::as_str) {
                        role.policies.extend(parse_policy(text, &format!("{} inline", r.address), &mut notes));
                    }
                }
                if r.text("permissions_boundary").is_some() {
                    notes.insert(format!("{}: a permissions boundary is not read, so it takes nothing away here", r.address));
                }
                roles.push(role);
            }
        }
        for (kind, field) in [("aws_iam_role_policy", "role"), ("aws_iam_user_policy", "user")] {
            for r in plan.of_kind(kind) {
                let statements = policy_of(r, "policy", &mut notes);
                match r.text(field).and_then(|n| roles.iter_mut().find(|x| x.name == n)) {
                    Some(role) => role.policies.extend(statements),
                    None => {
                        notes.insert(format!("{}: the {field} it belongs to is not in this plan", r.address));
                    }
                }
            }
        }
        for (kind, field) in [("aws_iam_role_policy_attachment", "role"), ("aws_iam_user_policy_attachment", "user")] {
            for r in plan.of_kind(kind) {
                let role = r.text(field).and_then(|n| roles.iter_mut().find(|x| x.name == n));
                match (role, r.text("policy_arn")) {
                    (Some(role), Some(arn)) => role.attached.push(arn.to_string()),
                    (Some(role), None) => {
                        notes.insert(format!("{}: the policy is not known until it is applied", r.address));
                        role.policies.push(everything(&r.address));
                    }
                    (None, _) => {
                        notes.insert(format!("{}: the {field} it belongs to is not in this plan", r.address));
                    }
                }
            }
        }
        for role in &mut roles {
            for arn in &role.attached {
                if let Some(p) = plan.of_kind("aws_iam_policy").find(|p| p.text("arn") == Some(arn)) {
                    role.policies.extend(policy_of(p, "policy", &mut notes));
                } else if let Some(known) = aws_managed(arn) {
                    role.policies.extend(known);
                } else {
                    notes.insert(format!("role {}: the text of {arn} is not in this plan", role.name));
                    role.policies.push(everything(arn));
                }
            }
        }
        let mut keys: Vec<Key> = plan
            .of_kind("aws_kms_key")
            .map(|r| {
                let mut ids: Vec<String> = [r.text("arn"), r.text("key_id")].into_iter().flatten().map(str::to_string).collect();
                if ids.is_empty() {
                    // A new key: only a policy for every key can name it.
                    ids.push(format!("arn:aws:kms:unknown:unknown:key/new-{}", r.address));
                }
                let mut policy = policy_of(r, "policy", &mut notes);
                if policy.is_empty() {
                    // Without a policy AWS writes the default one: IAM policies of the account decide.
                    policy = vec![Statement { principals: vec![("AWS".into(), ":root".into())], ..everything(&r.address) }];
                }
                Key { address: r.address.clone(), ids, policy }
            })
            .collect();
        for r in plan.of_kind("aws_kms_key_policy") {
            let id = r.text("key_id").map(str::to_string);
            let statements = policy_of(r, "policy", &mut notes);
            match keys.iter_mut().find(|k| id.as_ref().is_some_and(|i| k.ids.contains(i))) {
                Some(key) => key.policy = statements,
                None => {
                    notes.insert(format!("{}: the key it belongs to is not known", r.address));
                    keys.iter_mut().for_each(|k| k.policy.extend(statements.clone()));
                }
            }
        }
        for r in plan.of_kind("aws_kms_grant") {
            let sign = list(r.values.get("operations")).iter().any(|o| o == "Sign" || o == "CreateGrant");
            let who = r.text("grantee_principal").unwrap_or("*").to_string();
            if !sign {
                continue;
            }
            let statement = Statement { principals: vec![("AWS".into(), who)], ..everything(&r.address) };
            match keys.iter_mut().find(|k| k.ids.iter().any(|i| Some(i.as_str()) == r.text("key_id"))) {
                Some(key) => key.policy.push(statement),
                None => {
                    notes.insert(format!("{}: the key it belongs to is not known", r.address));
                    keys.iter_mut().for_each(|k| k.policy.push(statement.clone()));
                }
            }
        }
        let account_root = roles
            .iter()
            .map(|r| r.arn.as_str())
            .chain(keys.iter().flat_map(|k| k.ids.iter().map(String::as_str)))
            .find_map(|arn| arn.split(':').nth(4).filter(|a| a.len() == 12))
            .map_or_else(|| ":root".to_string(), |a| format!("arn:aws:iam::{a}:root"));
        World { account_root, roles, keys, notes }
    }

    fn is_account(&self, principal: &str) -> bool {
        principal == self.account_root || principal == ":root" || self.account_root.contains(&format!("::{principal}:")) || self.account_root == ":root" && principal.ends_with(":root")
    }

    fn names(&self, s: &Statement, role: &Role) -> bool {
        if s.not_principal {
            return s.allow;
        }
        s.principals.iter().any(|(kind, who)| kind == "AWS" && (who == "*" || who == &role.arn || who.ends_with(&role.arn) && role.arn.starts_with(':')))
    }

    fn known(&self, role: &Role) -> BTreeMap<String, String> {
        BTreeMap::from([("aws:principalarn".to_string(), role.arn.clone())])
    }

    fn own_policies(&mut self, role: usize, action: &str, resource: &[String]) -> Answer {
        let known = self.known(&self.roles[role]);
        decide(self.roles[role].policies.iter(), action, Some(resource), &known, &mut self.notes)
    }

    /// The answer of a key policy or trust policy for one role: named directly, or through the account.
    fn resource_policy(&mut self, statements: &[Statement], role: usize, action: &str) -> (Answer, bool) {
        let known = self.known(&self.roles[role]);
        let r = &self.roles[role];
        let direct: Vec<&Statement> = statements.iter().filter(|s| self.names(s, r)).collect();
        let account: Vec<&Statement> =
            statements.iter().filter(|s| s.principals.iter().any(|(k, w)| k == "AWS" && self.is_account(w))).collect();
        let mut notes = std::mem::take(&mut self.notes);
        let direct = decide(direct.into_iter(), action, None, &known, &mut notes);
        let account = decide(account.into_iter(), action, None, &known, &mut notes);
        self.notes = notes;
        (if account == Answer::Deny { Answer::Deny } else { direct }, account == Answer::Allow)
    }

    /// Every role this one can act as, with the reason, and whether it can give itself any policy.
    fn reach(&mut self, start: usize) -> (BTreeMap<usize, String>, Option<String>) {
        let mut reached = BTreeMap::from([(start, String::new())]);
        let mut all: Option<String> = None;
        let mut open = vec![start];
        while let Some(from) = open.pop() {
            let so_far = reached[&from].clone();
            let own = [self.roles[from].arn.clone()];
            let changes: &[&str] = if self.roles[from].is_user {
                &["iam:AttachUserPolicy", "iam:PutUserPolicy"]
            } else {
                &["iam:AttachRolePolicy", "iam:PutRolePolicy"]
            };
            for action in changes {
                if self.own_policies(from, action, &own) == Answer::Allow && all.is_none() {
                    all = Some(format!("{so_far}may give itself any policy ({action})"));
                }
            }
            for policy in self.roles[from].attached.clone() {
                if self.own_policies(from, "iam:CreatePolicyVersion", &[policy]) == Answer::Allow && all.is_none() {
                    all = Some(format!("{so_far}may rewrite its own policy (iam:CreatePolicyVersion)"));
                }
            }
            for to in 0..self.roles.len() {
                if reached.contains_key(&to) || self.roles[to].is_user {
                    continue;
                }
                let target = [self.roles[to].arn.clone()];
                let name = self.roles[to].name.clone();
                let trust = self.roles[to].trust.clone();
                let mine = self.own_policies(from, "sts:AssumeRole", &target);
                let (direct, account) = self.resource_policy(&trust, from, "sts:AssumeRole");
                let mut how = None;
                if direct != Answer::Deny && mine != Answer::Deny && (direct == Answer::Allow || account && mine == Answer::Allow) {
                    how = Some(format!("{so_far}may become {name}, "));
                } else if self.own_policies(from, "iam:UpdateAssumeRolePolicy", &target) == Answer::Allow {
                    how = Some(format!("{so_far}may rewrite who can become {name}, "));
                } else if self.own_policies(from, "iam:PassRole", &target) == Answer::Allow {
                    for (service, call) in PASS_TO {
                        let trusted = trust.iter().any(|s| s.allow && s.principals.iter().any(|(k, w)| k == "Service" && w == service));
                        if trusted && self.own_policies(from, call, &["*".to_string()]) == Answer::Allow {
                            how = Some(format!("{so_far}may pass the role {name} to {service}, "));
                        }
                    }
                }
                if let Some(how) = how {
                    reached.insert(to, how);
                    open.push(to);
                }
            }
        }
        (reached, all)
    }

    fn can_use(&mut self, role: usize, key: usize, any_policy: bool) -> Option<&'static str> {
        let (ids, policy) = (self.keys[key].ids.clone(), self.keys[key].policy.clone());
        for (action, words) in SIGNING {
            let own = if any_policy { Answer::Allow } else { self.own_policies(role, action, &ids) };
            let (direct, account) = self.resource_policy(&policy, role, action);
            if own == Answer::Deny || direct == Answer::Deny {
                continue;
            }
            if direct == Answer::Allow || account && own == Answer::Allow {
                return Some(words);
            }
        }
        None
    }
}

/// Who can take a role from a sign-in outside the account, such as GitHub Actions.
fn outside(role: &Role, notes: &mut BTreeSet<String>) -> (Vec<String>, bool) {
    let (mut who, mut anybody) = (Vec::new(), false);
    for s in role.trust.iter().filter(|s| s.allow && s.covers("sts:AssumeRoleWithWebIdentity", None)) {
        for (_, provider) in s.principals.iter().filter(|(k, _)| k == "Federated") {
            let host = provider.split_once("oidc-provider/").map_or(provider.as_str(), |x| x.1);
            let subject = format!("{host}:sub").to_lowercase();
            let mut limits = Vec::new();
            for c in &s.conditions {
                let operator = c.operator.strip_prefix("ForAnyValue:").unwrap_or(&c.operator);
                let key = c.key.to_lowercase();
                if key == subject && ["StringEquals", "StringLike"].contains(&operator) {
                    limits.extend(c.values.iter().cloned());
                } else if !(key.ends_with(":aud") && ["StringEquals", "StringLike"].contains(&operator)) {
                    notes.insert(format!("{}: condition {} on {}", s.label, c.operator, c.key));
                }
            }
            // "repo:*" and "*" name nobody in particular.
            if limits.is_empty() || limits.iter().any(|l| l.trim_start_matches("repo:").starts_with('*')) {
                anybody = true;
                who.push(format!("anybody with an account at {host}"));
            } else {
                who.extend(limits);
            }
        }
    }
    let any_account = |s: &&Statement| s.allow && s.conditions.is_empty() && s.principals.iter().any(|(k, w)| k == "AWS" && w == "*");
    if role.trust.iter().filter(any_account).any(|s| s.covers("sts:AssumeRole", None)) {
        anybody = true;
        who.push("anybody with an AWS account".into());
    }
    (who, anybody)
}

/// Would this outside sign-in get the role? `subject` is the `sub` of its token.
pub fn may_enter(plan: &Plan, role: &str, audience: &str, subject: &str) -> bool {
    let world = World::read(plan);
    let Some(role) = world.roles.iter().find(|r| r.name == role) else { return false };
    role.trust.iter().filter(|s| s.principals.iter().any(|(k, _)| k == "Federated")).any(|s| {
        let host = s.principals.iter().find_map(|(_, w)| w.split_once("oidc-provider/")).map_or("", |x| x.1).to_lowercase();
        let known = BTreeMap::from([(format!("{host}:sub"), subject.to_string()), (format!("{host}:aud"), audience.to_string())]);
        s.allow && s.covers("sts:AssumeRoleWithWebIdentity", None) && s.applies(&known, &mut BTreeSet::new())
    })
}

pub fn who_can_sign(plan: &Plan) -> Access {
    let mut world = World::read(plan);
    let mut access = Access::default();
    for role in 0..world.roles.len() {
        let name = world.roles[role].name.clone();
        let mut notes = std::mem::take(&mut world.notes);
        let (who, anybody) = outside(&world.roles[role], &mut notes);
        world.notes = notes;
        if !who.is_empty() {
            access.outside.insert(name.clone(), who);
        }
        let (mut reached, any_policy) = world.reach(role);
        if let Some(how) = &any_policy {
            // Any policy includes the right to rewrite every trust policy.
            for (other, role) in world.roles.iter().enumerate() {
                reached.entry(other).or_insert_with(|| format!("{how}, so may become {}, ", role.name));
            }
        }
        for key in 0..world.keys.len() {
            let mut ways = Vec::new();
            for (as_role, how) in &reached {
                if let Some(words) = world.can_use(*as_role, key, any_policy.is_some()) {
                    let prefix = match &any_policy {
                        Some(p) if how.is_empty() => format!("{p}, "),
                        _ => how.clone(),
                    };
                    ways.push(format!("{prefix}{words}"));
                }
            }
            if !ways.is_empty() {
                ways.sort_by_key(String::len);
                ways.truncate(3);
                let address = world.keys[key].address.clone();
                if anybody {
                    access.open_keys.insert(address.clone());
                }
                access.signers.entry(address).or_default().insert(name.clone(), ways);
            }
        }
    }
    // Principals a key policy names that this plan does not manage.
    for key in &world.keys {
        for s in key.policy.iter().filter(|s| s.allow && SIGNING.iter().any(|(a, _)| s.covers(a, None))) {
            for (_, who) in s.principals.iter().filter(|(k, _)| k == "AWS") {
                let managed = world.is_account(who) || world.roles.iter().any(|r| who.ends_with(&r.arn));
                if who == "*" && s.conditions.is_empty() {
                    access.open_keys.insert(key.address.clone());
                } else if !managed {
                    access.signers.entry(key.address.clone()).or_default().insert(who.clone(), vec![format!("{} names it", s.label)]);
                }
            }
        }
    }
    access.read_as_allowed = world.notes;
    access
}
