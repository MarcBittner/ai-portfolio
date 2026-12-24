//! The description file: names, limits and alarms.
use crate::model::{Cap, Emergency, Power, Powers, PriceRule, Rules, TRUE_PRICE};
use serde::Deserialize;
use std::collections::BTreeMap;

pub const MAX_BYTES: usize = 100 * 1024;
pub const MAX_KEYS: usize = 16;
pub const MAX_LOGINS: usize = 16;
const MAX_CAP: u64 = 1_000_000_000_000;

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Spec {
    pub promise: Promise,
    #[serde(default)]
    pub keys: toml::map::Map<String, toml::Value>,
    #[serde(default)]
    pub logins: BTreeMap<String, Login>,
    #[serde(default)]
    limits: Limits,
    #[serde(default)]
    alarms: Alarms,
    #[serde(default)]
    pub plan: PlanNames,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Promise {
    pub hours: u16,
    pub keys_needed: usize,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct KeyEntry {
    holder: String,
    may: Vec<String>,
    same_key_as: Option<String>,
}

/// Somebody who can ask for signatures, for descriptions without a Terraform plan.
#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Login {
    #[serde(default)]
    pub signs_with: Vec<String>,
    #[serde(default)]
    pub becomes: Vec<String>,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Limits {
    mint: Option<CapEntry>,
    redeem: Option<CapEntry>,
    swap: Option<SwapEntry>,
    window: Option<CapEntry>,
    price: Option<PriceEntry>,
    emergency_price: Option<EmergencyEntry>,
    admin: Option<AdminEntry>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct CapEntry {
    cap: u64,
    hours: u16,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct SwapEntry {
    cap: u64,
    hours: u16,
    below_percent: u16,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct PriceEntry {
    step_percent: u16,
    every_hours: u16,
    waits_hours: u16,
    max_age_hours: u16,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct EmergencyEntry {
    signatures: u8,
    lowest_percent: u16,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct AdminEntry {
    waits_hours: u16,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Alarms {
    compare: Option<CompareEntry>,
    admin_change: Option<AnnounceEntry>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct CompareEntry {
    every_minutes: u32,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
struct AnnounceEntry {
    announced: bool,
    cancelled_within_hours: u16,
}

#[derive(Debug, Clone, Default, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PlanNames {
    #[serde(default)]
    pub keys: String,
    #[serde(default)]
    pub limits: String,
}

/// One key of the design. `same` is the key it really is, when two names share one key.
#[derive(Debug, Clone)]
pub struct Key {
    pub name: String,
    pub holder: String,
    pub powers: Powers,
    pub same: Option<String>,
}

#[derive(Debug, Clone)]
pub struct Description {
    pub promise: Promise,
    pub keys: Vec<Key>,
    pub logins: BTreeMap<String, Login>,
    pub rules: Rules,
    pub plan: PlanNames,
}

fn between<T: PartialOrd + std::fmt::Display>(what: &str, v: T, low: T, high: T) -> Result<T, String> {
    if v < low || v > high {
        return Err(format!("{what} is {v}; it must be between {low} and {high}"));
    }
    Ok(v)
}

fn cap(what: &str, amount: u64, hours: u16) -> Result<Cap, String> {
    Ok(Cap {
        amount: between(&format!("limits.{what}.cap"), amount, 0, MAX_CAP)?,
        hours: between(&format!("limits.{what}.hours"), hours, 1, 72)?,
    })
}

fn looks_like_a_secret(text: &str) -> bool {
    let long_hex = text
        .split(|c: char| !c.is_ascii_alphanumeric())
        .any(|w| w.len() >= 40 && w.chars().all(|c| c.is_ascii_hexdigit()));
    long_hex || text.contains("PRIVATE KEY") || text.contains("AKIA")
}

impl Description {
    /// `overrides` are the limits the plan really deploys, such as ("redeem/cap", "300000").
    pub fn parse(text: &str, overrides: &[(String, String)]) -> Result<Description, String> {
        if text.len() > MAX_BYTES {
            return Err(format!("the file has {} bytes; at most {MAX_BYTES} are read", text.len()));
        }
        if looks_like_a_secret(text) {
            return Err("this looks like a real key. The file needs names only; remove it, and replace that key if it is in use".into());
        }
        let mut table: toml::Table = toml::from_str(text).map_err(|e| e.to_string())?;
        for (path, value) in overrides {
            apply(&mut table, path, value)?;
        }
        // Parse the text itself when nothing was replaced: only then do messages carry line numbers.
        let spec: Spec = if overrides.is_empty() {
            toml::from_str(text).map_err(|e| e.to_string())?
        } else {
            table.try_into().map_err(|e: toml::de::Error| e.to_string())?
        };
        spec.check()
    }
}

fn apply(table: &mut toml::Table, path: &str, value: &str) -> Result<(), String> {
    let bad = || format!("the plan sets the limit \"{path}\", which the description does not have");
    let (limit, field) = path.split_once('/').ok_or_else(bad)?;
    let entry = table
        .get_mut("limits")
        .and_then(|l| l.get_mut(limit))
        .and_then(|l| l.as_table_mut())
        .ok_or_else(bad)?;
    if !entry.contains_key(field) {
        return Err(bad());
    }
    let number: i64 = value
        .parse()
        .map_err(|_| format!("the plan sets the limit \"{path}\" to \"{value}\", which is not a whole number"))?;
    entry.insert(field.to_string(), toml::Value::Integer(number));
    Ok(())
}

impl Spec {
    fn check(self) -> Result<Description, String> {
        between("promise.hours", self.promise.hours, 1, 72)?;
        between("promise.keys_needed", self.promise.keys_needed, 1, 3)?;
        if self.keys.is_empty() {
            return Err("no keys: write at least one line under [keys]".into());
        }
        if self.keys.len() > MAX_KEYS {
            return Err(format!(
                "{} keys; this tool searches at most {MAX_KEYS}. Describe one system at a time",
                self.keys.len()
            ));
        }
        if self.logins.len() > MAX_LOGINS {
            return Err(format!("{} logins; at most {MAX_LOGINS} are read", self.logins.len()));
        }
        let mut keys = Vec::new();
        for (name, value) in &self.keys {
            let entry: KeyEntry = value.clone().try_into().map_err(|e: toml::de::Error| format!("keys.{name}: {}", e.message()))?;
            let mut powers = Powers::default();
            for word in &entry.may {
                let power = Power::from_word(word).ok_or_else(|| {
                    let known: Vec<_> = Power::ALL.iter().map(|p| p.word()).collect();
                    format!("keys.{name}: \"{word}\" is not a power. Known: {}", known.join(", "))
                })?;
                powers = powers.with(power);
            }
            keys.push(Key { name: name.clone(), holder: entry.holder, powers, same: entry.same_key_as });
        }
        for key in &mut keys {
            key.same = Self::follow(&self.keys, &key.name)?;
        }
        self.check_logins()?;

        let l = &self.limits;
        let rules = Rules {
            hours: self.promise.hours,
            mint: l.mint.as_ref().map(|c| cap("mint", c.cap, c.hours)).transpose()?,
            redeem: l.redeem.as_ref().map(|c| cap("redeem", c.cap, c.hours)).transpose()?,
            swap: match &l.swap {
                Some(s) => Some((cap("swap", s.cap, s.hours)?, between("limits.swap.below_percent", s.below_percent, 0, 100)?)),
                None => None,
            },
            window: l.window.as_ref().map(|c| cap("window", c.cap, c.hours)).transpose()?,
            price: match &l.price {
                Some(p) => PriceRule {
                    step_percent: between("limits.price.step_percent", p.step_percent, 0, 50)?,
                    every_hours: between("limits.price.every_hours", p.every_hours, 1, 72)?,
                    waits_hours: between("limits.price.waits_hours", p.waits_hours, 0, 72)?,
                    max_age_hours: between("limits.price.max_age_hours", p.max_age_hours, 1, 72)?,
                },
                None => PriceRule { step_percent: 0, every_hours: 1, waits_hours: 0, max_age_hours: 72 },
            },
            emergency: match &l.emergency_price {
                Some(e) => Some(Emergency {
                    signatures: between("limits.emergency_price.signatures", e.signatures, 1, 2)?,
                    lowest: between("limits.emergency_price.lowest_percent", e.lowest_percent, 1, 100)? * (TRUE_PRICE / 100),
                }),
                None => None,
            },
            admin_waits: l.admin.as_ref().map(|a| a.waits_hours),
            compare_minutes: match &self.alarms.compare {
                Some(c) => Some(between("alarms.compare.every_minutes", c.every_minutes, 1, 72 * 60)?),
                None => None,
            },
            cancelled_within: self.alarms.admin_change.as_ref().filter(|a| a.announced).map(|a| a.cancelled_within_hours),
        };
        let all = keys.iter().fold(Powers::default(), |a, k| a.union(k.powers));
        for (power, there, line) in [
            (Power::Mint, rules.mint.is_some(), "mint = { cap = ..., hours = 24 }"),
            (Power::Redeem, rules.redeem.is_some(), "redeem = { cap = ..., hours = 24 }"),
            (Power::Swap, rules.swap.is_some(), "swap = { cap = ..., hours = 24, below_percent = 2 }"),
            (Power::Price, l.price.is_some(), "price = { step_percent = 10, every_hours = 1, waits_hours = 1, max_age_hours = 24 }"),
            (Power::Emergency1, rules.emergency.is_some(), "emergency_price = { signatures = 2, lowest_percent = 1 }"),
            (Power::Admin, rules.admin_waits.is_some(), "admin = { waits_hours = 48 }"),
        ] {
            if all.has(power) && !there {
                return Err(format!("a key may \"{}\" but there is no limit for it. Add under [limits]: {line}", power.word()));
            }
        }
        if let Some(e) = &rules.emergency {
            if e.signatures == 2 && all.has(Power::Emergency1) != all.has(Power::Emergency2) {
                return Err("the emergency price needs two signatures: give emergency-price-1 and emergency-price-2 to keys".into());
            }
        }
        Ok(Description { promise: self.promise, keys, logins: self.logins, rules, plan: self.plan })
    }

    fn follow(keys: &toml::Table, name: &str) -> Result<Option<String>, String> {
        let mut path = vec![name.to_string()];
        loop {
            let last = &path[path.len() - 1];
            let Some(entry) = keys.get(last) else {
                return Err(format!("keys.{}: same_key_as names \"{last}\", which is not a key", path[path.len() - 2]));
            };
            match entry.get("same_key_as").and_then(|v| v.as_str()) {
                None => return Ok(if path.len() > 1 { path.pop() } else { None }),
                Some(next) if path.iter().any(|p| p == next) => {
                    path.push(next.to_string());
                    return Err(format!("the keys go round in a circle: {}", path.join(" -> ")));
                }
                Some(next) => path.push(next.to_string()),
            }
        }
    }

    fn check_logins(&self) -> Result<(), String> {
        for (name, login) in &self.logins {
            for key in &login.signs_with {
                if !self.keys.contains_key(key) {
                    return Err(format!("logins.{name}: \"{key}\" is not a key"));
                }
            }
        }
        // Depth-first with the path at hand, so the message can name the circle.
        fn walk<'a>(logins: &'a BTreeMap<String, Login>, name: &'a str, path: &mut Vec<&'a str>, done: &mut Vec<&'a str>) -> Result<(), String> {
            if path.contains(&name) {
                path.push(name);
                return Err(format!("the logins go round in a circle: {}", path.join(" -> ")));
            }
            if done.contains(&name) {
                return Ok(());
            }
            let login = logins.get(name).ok_or_else(|| format!("\"{name}\" is not a login"))?;
            path.push(name);
            for next in &login.becomes {
                walk(logins, next, path, done)?;
            }
            path.pop();
            done.push(name);
            Ok(())
        }
        let mut done = Vec::new();
        for name in self.logins.keys() {
            walk(&self.logins, name, &mut Vec::new(), &mut done)?;
        }
        Ok(())
    }
}
