//! Reads `terraform show -json` output: the resources as they will be after the change.
use serde_json::Value;

#[derive(Debug, Clone)]
pub struct Resource {
    pub address: String,
    pub kind: String,
    pub values: Value,
    /// Attributes Terraform only knows after the change is applied.
    unknown: Value,
}

impl Resource {
    pub fn text(&self, name: &str) -> Option<&str> {
        self.values.get(name).and_then(Value::as_str).filter(|s| !s.is_empty())
    }
    pub fn is_unknown(&self, name: &str) -> bool {
        self.unknown.get(name) == Some(&Value::Bool(true))
    }
}

#[derive(Debug, Clone)]
pub struct Plan {
    pub resources: Vec<Resource>,
    configuration: Value,
}

impl Plan {
    pub fn parse(text: &str) -> Result<Plan, String> {
        let document: Value = serde_json::from_str(text).map_err(|e| format!("the plan is not JSON: {e}"))?;
        let root = document
            .pointer("/planned_values/root_module")
            .ok_or("the plan has no planned_values. Write it with: terraform show -json tfplan > plan.json")?;
        let mut resources = Vec::new();
        collect(root, &mut resources);
        for change in document.get("resource_changes").and_then(Value::as_array).into_iter().flatten() {
            let address = change.get("address").and_then(Value::as_str);
            if let Some(r) = resources.iter_mut().find(|r| Some(r.address.as_str()) == address) {
                r.unknown = change.pointer("/change/after_unknown").cloned().unwrap_or(Value::Null);
            }
        }
        Ok(Plan { resources, configuration: document.get("configuration").cloned().unwrap_or(Value::Null) })
    }

    pub fn of_kind<'a>(&'a self, kind: &'a str) -> impl Iterator<Item = &'a Resource> {
        self.resources.iter().filter(move |r| r.kind == kind)
    }

    /// The KMS key behind an alias, as a resource address.
    pub fn key_behind(&self, alias: &str) -> Result<String, String> {
        let entry = self
            .of_kind("aws_kms_alias")
            .find(|r| r.text("name") == Some(alias))
            .ok_or_else(|| format!("the plan has no aws_kms_alias named \"{alias}\""))?;
        if let Some(target) = entry.text("target_key_id") {
            let by_id = |r: &&Resource| [r.text("key_id"), r.text("arn"), r.text("id")].contains(&Some(target));
            return match self.of_kind("aws_kms_key").find(by_id) {
                Some(key) => Ok(key.address.clone()),
                None => Err(format!("{alias} points at the key {target}, which this plan does not manage")),
            };
        }
        self.reference(entry, "target_key_id").ok_or_else(|| {
            format!("the plan does not say yet which key {alias} points at. Apply the new key first, then plan again")
        })
    }

    /// For a key that does not exist yet: the address written in the configuration, if it is a plain one.
    fn reference(&self, resource: &Resource, attribute: &str) -> Option<String> {
        let (module_path, local) = resource.address.split_at(resource.address.rfind(&format!("{}.", resource.kind))?);
        let mut module = self.configuration.get("root_module")?;
        for name in module_path.split('.').filter(|p| !p.is_empty() && *p != "module") {
            module = module.pointer(&format!("/module_calls/{}/module", name.split('[').next()?))?;
        }
        let found = module.get("resources")?.as_array()?.iter().find(|r| r.get("address").and_then(Value::as_str) == Some(local))?;
        let first = found.pointer(&format!("/expressions/{attribute}/references/0"))?.as_str()?;
        let parts: Vec<&str> = first.split('.').take(2).collect();
        let address = format!("{module_path}{}", parts.join("."));
        self.of_kind("aws_kms_key").find(|r| r.address == address).map(|r| r.address.clone())
    }

    /// Limits written as `aws_ssm_parameter` under a prefix: ("redeem/cap", "300000").
    pub fn limits(&self, prefix: &str) -> Vec<(String, String)> {
        if prefix.is_empty() {
            return Vec::new();
        }
        self.of_kind("aws_ssm_parameter")
            .filter_map(|r| {
                let path = r.text("name")?.strip_prefix(prefix)?;
                Some((path.to_string(), r.text("value").unwrap_or("unknown until applied").to_string()))
            })
            .collect()
    }
}

fn collect(module: &Value, out: &mut Vec<Resource>) {
    for r in module.get("resources").and_then(Value::as_array).into_iter().flatten() {
        if r.get("mode").and_then(Value::as_str) != Some("managed") {
            continue;
        }
        let word = |name: &str| r.get(name).and_then(Value::as_str).unwrap_or_default().to_string();
        out.push(Resource {
            address: word("address"),
            kind: word("type"),
            values: r.get("values").cloned().unwrap_or(Value::Null),
            unknown: Value::Null,
        });
    }
    for child in module.get("child_modules").and_then(Value::as_array).into_iter().flatten() {
        collect(child, out);
    }
}
