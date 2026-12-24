//! The one rule of the gate: no change may lower the number of keys a thief needs, or raise what one key
//! can cost, without a person agreeing.
use crate::model::{Loss, Powers};
use crate::report::{Design, Outcome, Searcher};
use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Verdict {
    Pass,
    Person,
    Blocked,
}

impl Verdict {
    pub fn exit_code(self) -> u8 {
        self as u8
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct Change {
    pub what: String,
    pub before: Loss,
    pub after: Loss,
}

#[derive(Debug, Clone, Serialize)]
pub struct Decision {
    pub verdict: Verdict,
    pub exit_code: u8,
    pub reasons: Vec<String>,
    /// Keys a thief needs for a token without a bond. None: more than two.
    pub needs_before: Option<usize>,
    pub needs_after: Option<usize>,
    pub one_key_costs: Vec<Change>,
    /// The attack behind the worst reason, step by step.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attack: Option<Attack>,
    pub read_as_allowed: Vec<String>,
    pub states: u64,
}

#[derive(Debug, Clone, Serialize)]
pub struct Attack {
    pub stolen: Vec<String>,
    #[serde(flatten)]
    pub outcome: Outcome,
}

const TRIED: usize = 2;

fn needs(sets: &[Vec<String>]) -> usize {
    sets.first().map_or(TRIED + 1, Vec::len)
}

pub fn check(base: &Design, head: &Design, description_changed: bool) -> Result<Decision, String> {
    let (mut before, mut after) = (Searcher::default(), Searcher::default());
    let base_sets = base.smallest_sets(&mut before, TRIED)?;
    let head_sets = head.smallest_sets(&mut after, TRIED)?;
    let mut verdict = Verdict::Pass;
    let mut reasons = Vec::new();
    let mut stolen: Option<Vec<String>> = None;

    let (was, is) = (needs(&base_sets), needs(&head_sets));
    let count = |n: usize| if n > TRIED { format!("more than {TRIED}") } else { n.to_string() };
    if is < was {
        verdict = Verdict::Blocked;
        let set = head_sets.first().cloned().unwrap_or_default();
        let titles: Vec<String> = set.iter().filter_map(|id| head.unit(id)).map(|u| u.title.clone()).collect();
        let now = if titles.is_empty() { "anybody can do it".to_string() } else { format!("now enough: the {}", titles.join(" and the ")) };
        reasons.push(format!("Keys a thief needs for a token without a bond: {} before, {} after ({now})", count(was), count(is)));
        stolen = Some(set);
    }

    let mut costs = Vec::new();
    let mut compare = |what: String, id: Option<String>, old: Powers, new: Powers| -> Result<(), String> {
        let (old, new) = (base.loss(&mut before, old)?, head.loss(&mut after, new)?);
        if new > old {
            let this = if new == Loss::NoLimit { Verdict::Blocked } else { Verdict::Person };
            if this > verdict || stolen.is_none() {
                stolen = Some(id.into_iter().collect());
            }
            verdict = verdict.max(this);
            reasons.push(format!("Loss of one key rises: the {what}, from {old} to {new}"));
            costs.push(Change { what, before: old, after: new });
        }
        Ok(())
    };
    let unit_with = |d: &Design, name: &str| d.units.iter().find(|u| u.names.iter().any(|n| n == name)).cloned();
    for key in &head.description.keys {
        let old = unit_with(base, &key.name).map_or(Powers::default(), |u| u.powers);
        if let Some(unit) = unit_with(head, &key.name) {
            compare(format!("{} key", key.name.replace('_', " ")), Some(unit.id.clone()), old, unit.powers)?;
        }
    }
    let reach = |d: &Design, name: &str| {
        let keys = d.logins.get(name).cloned().unwrap_or_default();
        d.units.iter().filter(|u| keys.contains(&u.id)).fold(Powers::default(), |a, u| a.union(u.powers))
    };
    for name in head.logins.keys().filter(|n| head.logins[*n].len() > 1 || !base.logins.contains_key(*n)) {
        let id = head.unit(&format!("login:{name}")).map(|u| u.id.clone()).or_else(|| head.logins[name].first().cloned());
        compare(format!("{name} login"), id, reach(base, name), reach(head, name))?;
    }

    if description_changed {
        verdict = verdict.max(Verdict::Person);
        reasons.push("The description file itself changed. Only a person may agree to that".into());
    }
    if verdict == Verdict::Pass {
        reasons.push(format!("A thief still needs {} keys, and no single key costs more than before", count(is)));
    }
    let attack = match stolen {
        Some(ids) => {
            let refs: Vec<&str> = ids.iter().map(String::as_str).collect();
            let outcome = head.attack(&mut after, &refs)?;
            Some(Attack { stolen: ids, outcome })
        }
        None => None,
    };
    let shown = |n: usize| (n <= TRIED).then_some(n);
    Ok(Decision {
        verdict,
        exit_code: verdict.exit_code(),
        reasons,
        needs_before: shown(was),
        needs_after: shown(is),
        one_key_costs: costs,
        attack,
        read_as_allowed: head.read_as_allowed.clone(),
        states: before.states + after.states,
    })
}
