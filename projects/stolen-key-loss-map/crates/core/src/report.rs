//! The answer for a whole design: one row for each key, one cell for each pair, the smallest sets.
use crate::iam::{self, Access};
use crate::model::{thousands, Loss, Power, Powers, Rules, TRUE_PRICE};
use crate::plan::Plan;
use crate::search::{paid, search, useful, Machine, Move, Paused, Reaction};
use crate::spec::Description;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};

/// The whole report stops with a message when it needs more states than this.
pub const TOTAL_STATES: u64 = 1_200_000;

/// What a thief does, in a form the thief program can carry out.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "do", rename_all = "kebab-case")]
pub enum Action {
    Approve,
    Mint { amount: u64 },
    Redeem { amount: u64 },
    Swap { amount: u64, price: u16 },
    Window { amount: u64 },
    Publish { price: u16 },
    SignPrice { price: u16, signer: u8 },
    SendPrice { price: u16 },
    Stop,
    Start,
    FalseMatch,
    Queue,
    Execute,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Step {
    pub n: Option<usize>,
    /// Hours and minutes since the theft, as "24:15".
    pub at: String,
    pub hour: u16,
    pub by_thief: bool,
    pub text: String,
    /// The rule that allowed it.
    pub rule: String,
    pub loss_so_far: Loss,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub action: Option<Action>,
    /// The stolen key that signs this step.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub key: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct Outcome {
    pub loss: Loss,
    /// Can a token without a bond exist, or an admin change come through?
    pub breaks_rule: bool,
    pub ends: String,
    pub steps: Vec<Step>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum UnitKind {
    Key,
    /// Somebody the cloud lets sign with more than one key.
    Login,
}

/// One thing a thief can steal.
#[derive(Debug, Clone, Serialize)]
pub struct Unit {
    pub id: String,
    pub kind: UnitKind,
    pub title: String,
    /// The keys of the design that this really is.
    pub names: Vec<String>,
    /// The keys whose files a thief has with it.
    pub files: Vec<String>,
    pub holder: String,
    /// Who the cloud lets sign, and how. Empty without a plan.
    pub signers: Vec<Signer>,
    #[serde(skip)]
    pub powers: Powers,
}

#[derive(Debug, Clone, Serialize)]
pub struct Signer {
    pub name: String,
    pub how: Vec<String>,
    pub from_outside: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct Design {
    pub description: Description,
    pub units: Vec<Unit>,
    /// Every login and the keys it reaches, also those that reach only one.
    pub logins: BTreeMap<String, Vec<String>>,
    /// Powers that need no theft, because anybody can ask for the signature.
    pub open: Powers,
    pub read_as_allowed: Vec<String>,
    pub from_plan: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct Row {
    #[serde(flatten)]
    pub unit: Unit,
    pub may: Vec<String>,
    #[serde(flatten)]
    pub outcome: Outcome,
}

#[derive(Debug, Clone, Serialize)]
pub struct Pair {
    pub a: String,
    pub b: String,
    #[serde(flatten)]
    pub outcome: Outcome,
}

#[derive(Debug, Clone, Serialize)]
pub struct Report {
    pub hours: u16,
    pub design_needs: usize,
    /// How many keys a thief needs for a token without a bond; None if more than were tried.
    pub needs: Option<usize>,
    pub tried_up_to: usize,
    pub sentence: String,
    pub rows: Vec<Row>,
    pub pairs: Vec<Pair>,
    pub smallest_sets: Vec<Vec<String>>,
    pub read_as_allowed: Vec<String>,
    pub states: u64,
    pub searches: usize,
}

/// Remembers answers, because many keys and pairs come down to the same useful powers.
#[derive(Default)]
pub struct Searcher {
    seen: HashMap<Powers, (Loss, Vec<(u16, Move)>)>,
    pub states: u64,
    pub searches: usize,
}

impl Searcher {
    fn ask(&mut self, rules: &Rules, powers: Powers) -> Result<(Loss, Vec<(u16, Move)>), String> {
        let powers = useful(rules, powers);
        if let Some(known) = self.seen.get(&powers) {
            return Ok(known.clone());
        }
        let found = search(rules, powers, TOTAL_STATES.saturating_sub(self.states).max(1))?;
        self.states += found.states;
        self.searches += 1;
        let answer = (found.loss, found.moves);
        self.seen.insert(powers, answer.clone());
        Ok(answer)
    }
}

pub fn price_text(price: u16) -> String {
    let text = format!("{}.{:04}", price / TRUE_PRICE, price % TRUE_PRICE);
    let short = text.trim_end_matches('0');
    if short.len() < 4 { text[..4].to_string() } else { short.to_string() }
}

impl Design {
    pub fn read(description: &str, plan: Option<&str>) -> Result<Design, String> {
        let first = Description::parse(description, &[])?;
        let Some(plan) = plan else { return Design::without_plan(first) };
        let plan = Plan::parse(plan)?;
        let description = Description::parse(description, &plan.limits(&first.plan.limits))?;
        Design::with_plan(description, &plan)
    }

    fn without_plan(description: Description) -> Result<Design, String> {
        let mut units: Vec<Unit> = Vec::new();
        for key in &description.keys {
            let real = key.same.clone().unwrap_or_else(|| key.name.clone());
            add_key(&mut units, &real, key);
        }
        let real = |name: &String| units.iter().find(|u| u.names.contains(name)).map(|u| u.id.clone());
        let mut logins = BTreeMap::new();
        for name in description.logins.keys() {
            let mut reached = vec![name];
            let mut at = 0;
            while at < reached.len() {
                for next in &description.logins[reached[at]].becomes {
                    if !reached.contains(&next) {
                        reached.push(next);
                    }
                }
                at += 1;
            }
            let mut keys: Vec<String> = reached.iter().flat_map(|l| &description.logins[*l].signs_with).filter_map(real).collect();
            keys.sort();
            keys.dedup();
            logins.insert(name.clone(), keys);
        }
        for unit in &mut units {
            for (login, keys) in &logins {
                if keys.contains(&unit.id) {
                    unit.signers.push(Signer { name: login.clone(), how: vec!["the description says so".into()], from_outside: Vec::new() });
                }
            }
        }
        Ok(Design::finish(description, units, logins, Powers::default(), Vec::new(), false))
    }

    fn with_plan(description: Description, plan: &Plan) -> Result<Design, String> {
        let access: Access = iam::who_can_sign(plan);
        let mut units: Vec<Unit> = Vec::new();
        let mut address_of: BTreeMap<String, String> = BTreeMap::new();
        let mut open = Powers::default();
        for key in &description.keys {
            let alias = format!("{}{}", description.plan.keys, key.name.replace('_', "-"));
            let address = plan.key_behind(&alias)?;
            let id = address_of.entry(address.clone()).or_insert_with(|| key.name.clone()).clone();
            add_key(&mut units, &id, key);
            if access.open_keys.contains(&address) {
                open = open.union(key.powers);
            }
        }
        let mut logins: BTreeMap<String, Vec<String>> = BTreeMap::new();
        for (address, id) in &address_of {
            let Some(unit) = units.iter_mut().find(|u| &u.id == id) else { continue };
            for (name, how) in access.signers.get(address).into_iter().flatten() {
                unit.signers.push(Signer {
                    name: name.clone(),
                    how: how.clone(),
                    from_outside: access.outside.get(name).cloned().unwrap_or_default(),
                });
                logins.entry(name.clone()).or_default().push(id.clone());
            }
        }
        let read_as_allowed = access.read_as_allowed.into_iter().collect();
        Ok(Design::finish(description, units, logins, open, read_as_allowed, true))
    }

    fn finish(description: Description, mut units: Vec<Unit>, mut logins: BTreeMap<String, Vec<String>>, open: Powers, read_as_allowed: Vec<String>, from_plan: bool) -> Design {
        let order: Vec<String> = units.iter().map(|u| u.id.clone()).collect();
        for (name, keys) in &mut logins {
            keys.sort_by_key(|k| order.iter().position(|o| o == k));
            if keys.len() > 1 {
                let own: Vec<&Unit> = units.iter().filter(|u| u.kind == UnitKind::Key && keys.contains(&u.id)).collect();
                let powers = own.iter().fold(Powers::default(), |a, u| a.union(u.powers));
                let names = own.iter().flat_map(|u| u.names.clone()).collect();
                units.push(Unit {
                    id: format!("login:{name}"),
                    kind: UnitKind::Login,
                    title: format!("{name} login"),
                    names,
                    files: keys.clone(),
                    holder: format!("signs with {} keys", keys.len()),
                    signers: Vec::new(),
                    powers,
                });
            }
        }
        Design { description, units, logins, open, read_as_allowed, from_plan }
    }

    pub fn unit(&self, id: &str) -> Option<&Unit> {
        self.units.iter().find(|u| u.id == id)
    }

    fn powers_of(&self, ids: &[&str]) -> Powers {
        self.units.iter().filter(|u| ids.contains(&u.id.as_str())).fold(self.open, |a, u| a.union(u.powers))
    }

    pub fn loss(&self, s: &mut Searcher, powers: Powers) -> Result<Loss, String> {
        Ok(s.ask(&self.description.rules, powers.union(self.open))?.0)
    }

    /// Only creating tokens and buying below the price can make a token without a bond, so the other
    /// ways to gain are taken from the thief for this question.
    pub fn breaks_rule(&self, s: &mut Searcher, powers: Powers) -> Result<bool, String> {
        let powers = powers.union(self.open).without(Power::Redeem).without(Power::Swap);
        Ok(s.ask(&self.description.rules, powers)?.0 > Loss::ZERO)
    }

    pub fn attack(&self, s: &mut Searcher, ids: &[&str]) -> Result<Outcome, String> {
        let powers = self.powers_of(ids);
        let (loss, moves) = s.ask(&self.description.rules, powers)?;
        let breaks_rule = self.breaks_rule(s, powers)?;
        let (steps, ends) = self.tell(powers, ids, loss, &moves);
        Ok(Outcome { loss, breaks_rule, ends, steps })
    }

    /// The stolen key file that carries a power, preferring the thief's own over an open one.
    fn file_for(&self, ids: &[&str], power: Power) -> Option<String> {
        let files: Vec<&String> = self.units.iter().filter(|u| ids.contains(&u.id.as_str())).flat_map(|u| &u.files).collect();
        let keys = || self.units.iter().filter(|u| u.kind == UnitKind::Key && u.powers.has(power));
        keys().find(|u| files.contains(&&u.id)).or_else(|| keys().next()).map(|u| u.id.clone())
    }

    /// Plays the moves again and tells them as steps, with what the company's side does in between.
    fn tell(&self, powers: Powers, ids: &[&str], loss: Loss, moves: &[(u16, Move)]) -> (Vec<Step>, String) {
        let rules = &self.description.rules;
        let machine = Machine::new(rules, powers);
        let mut state = machine.start();
        let mut steps: Vec<Step> = Vec::new();
        let mut so_far = Loss::ZERO;
        let mut n = 0;
        let mut first_bad = None;
        let (mut paused_after, mut restarted) = (None, false);
        let last_hour = moves.last().map_or(0, |m| m.0);
        let mut left = moves;
        while state.hour < rules.hours && !moves.is_empty() {
            while let Some(((hour, m), rest)) = left.split_first() {
                if *hour != state.hour {
                    break;
                }
                left = rest;
                let before = state;
                if let Some((next, gain)) = machine.apply(&state, *m) {
                    state = next;
                    so_far = so_far.plus(gain);
                }
                restarted |= matches!(m, Move::Start | Move::FalseMatch);
                if first_bad.is_none() && (state.loose || state.price != TRUE_PRICE || state.pending.is_some()) {
                    first_bad = Some(u32::from(state.hour) * 60);
                }
                for (text, rule, action, power) in tell_move(rules, *m, before.price) {
                    n += 1;
                    if matches!(action, Action::Mint { .. }) && *m == Move::Execute {
                        so_far = Loss::NoLimit;
                    }
                    steps.push(Step {
                        n: Some(n),
                        at: clock(u32::from(state.hour) * 60),
                        hour: state.hour,
                        by_thief: true,
                        text,
                        rule,
                        loss_so_far: so_far,
                        action: Some(action),
                        key: power.and_then(|p| self.file_for(ids, p)),
                    });
                }
            }
            if state.hour > last_hour && paused_after.is_some() && state.paused != Paused::No {
                break;
            }
            let hour = state.hour;
            let (next, events) = machine.pass_hour(&state);
            for e in events {
                let (minute, text, rule) = match e {
                    Reaction::Paused { minute } => {
                        paused_after = paused_after.or(first_bad.map(|b| minute - b));
                        (minute, "The comparison does not match. The watcher pauses the ledger.".to_string(), format!("Alarm: compare every {} minutes", rules.compare_minutes.unwrap_or(0)))
                    }
                    Reaction::ChangeCancelled if so_far == Loss::NoLimit => continue,
                    Reaction::ChangeCancelled => (u32::from(hour + 1) * 60, "A person cancels the announced admin change.".to_string(), "Alarm: admin change announced".to_string()),
                    Reaction::PriceTooOld if hour < last_hour => (u32::from(hour + 1) * 60, "The price is too old. Buying and swapping stop.".to_string(), format!("Alarm: a price counts for {} hours", rules.price.max_age_hours)),
                    Reaction::PriceTooOld => continue,
                };
                steps.push(Step { n: None, at: clock(minute), hour: hour + 1, by_thief: false, text, rule, loss_so_far: so_far, action: None, key: None });
            }
            state = next;
        }
        let ends = if loss == Loss::ZERO {
            if powers.has(Power::Mint) && !powers.has(Power::Approve) {
                match rules.compare_minutes {
                    Some(m) => format!("Nothing reaches the thief. Tokens created for known customers are found by the comparison after {}.", span(m)),
                    None => "Nothing reaches the thief, but nobody would notice tokens created for customers.".to_string(),
                }
            } else {
                "Nothing is lost.".to_string()
            }
        } else if loss == Loss::NoLimit {
            match rules.admin_waits {
                Some(w) => format!("Nobody cancels the admin change in the {w} h it waits."),
                None => String::new(),
            }
        } else {
            match (paused_after, restarted) {
                (Some(m), false) => format!("The comparison stops it after {}.", span(m)),
                (Some(m), true) => format!("The comparison stops it after {}, but the thief starts it again. Nothing stops it for good.", span(m)),
                (None, _) => format!("Nothing stops it within {} hours.", rules.hours),
            }
        };
        (steps, ends)
    }

    pub fn may(&self, powers: Powers) -> Vec<String> {
        let r = &self.description.rules;
        powers
            .iter()
            .map(|p| match p {
                Power::Mint => cap_text("create tokens in approved accounts", r.mint),
                Power::Redeem => cap_text("destroy tokens and name who is paid", r.redeem),
                Power::Approve => "approve accounts".into(),
                Power::Price => format!("move the price {} % a step, every {} h", r.price.step_percent, r.price.every_hours),
                Power::Emergency1 => "sign an emergency price as first signer".into(),
                Power::Emergency2 => "sign an emergency price as second signer".into(),
                Power::Stop => "pause".into(),
                Power::Start => "start again after a pause".into(),
                Power::Admin => format!("change anything, after {} h", r.admin_waits.unwrap_or(0)),
                Power::Swap => cap_text("sign swap quotes", r.swap.map(|s| s.0)),
                Power::Compare => "report that tokens and bonds match".into(),
            })
            .collect()
    }

    /// `up_to` keys at once: 2 for the page, 3 for the command line.
    pub fn report(&self, up_to: usize) -> Result<Report, String> {
        let mut s = Searcher::default();
        let ids: Vec<&str> = self.units.iter().map(|u| u.id.as_str()).collect();
        let mut rows = Vec::new();
        for unit in &self.units {
            rows.push(Row { unit: unit.clone(), may: self.may(unit.powers), outcome: self.attack(&mut s, &[&unit.id])? });
        }
        let mut pairs = Vec::new();
        for (i, a) in ids.iter().enumerate() {
            for b in &ids[i + 1..] {
                pairs.push(Pair { a: a.to_string(), b: b.to_string(), outcome: self.attack(&mut s, &[a, b])? });
            }
        }
        let smallest_sets = self.smallest_sets(&mut s, up_to)?;
        let needs = smallest_sets.first().map(Vec::len);
        Ok(Report {
            hours: self.description.promise.hours,
            design_needs: self.description.promise.keys_needed,
            needs,
            tried_up_to: up_to,
            sentence: self.sentence(needs, up_to, &smallest_sets),
            rows,
            pairs,
            smallest_sets,
            read_as_allowed: self.read_as_allowed.clone(),
            states: s.states,
            searches: s.searches,
        })
    }

    /// The smallest sets that break "no token without a bond"; none contains another.
    pub fn smallest_sets(&self, s: &mut Searcher, up_to: usize) -> Result<Vec<Vec<String>>, String> {
        let mut found: Vec<Vec<String>> = Vec::new();
        if self.breaks_rule(s, Powers::default())? {
            return Ok(vec![Vec::new()]);
        }
        let mut sets: Vec<Vec<usize>> = (0..self.units.len()).map(|i| vec![i]).collect();
        for size in 1..=up_to {
            let mut larger = Vec::new();
            for set in sets {
                let ids: Vec<String> = set.iter().map(|i| self.units[*i].id.clone()).collect();
                if found.iter().any(|f| f.iter().all(|id| ids.contains(id))) {
                    continue;
                }
                let powers = set.iter().fold(Powers::default(), |a, i| a.union(self.units[*i].powers));
                if self.breaks_rule(s, powers)? {
                    found.push(ids);
                } else if size < up_to {
                    let last = set[set.len() - 1];
                    larger.extend((last + 1..self.units.len()).map(|i| [set.clone(), vec![i]].concat()));
                }
            }
            sets = larger;
        }
        Ok(found)
    }

    fn sentence(&self, needs: Option<usize>, up_to: usize, sets: &[Vec<String>]) -> String {
        let word = |n: usize| match n {
            0 => "no key".to_string(),
            1 => "one key".to_string(),
            2 => "two keys".to_string(),
            3 => "three keys".to_string(),
            n => format!("{n} keys"),
        };
        let design = self.description.promise.keys_needed;
        let says = format!("The design says a thief needs {}. As {},", word(design), if self.from_plan { "deployed" } else { "described" });
        let singles: Vec<String> = sets
            .iter()
            .filter(|s| s.len() == 1)
            .filter_map(|s| self.unit(&s[0]))
            .map(|u| format!("the {}", u.title))
            .collect();
        match needs {
            Some(0) => format!("{says} none is needed: anybody can ask for the signature."),
            Some(1) if design > 1 => format!("{says} one is enough: {}.", singles.join(", or ")),
            Some(n) if n < design => format!("{says} {} are enough.", word(n)),
            Some(n) if n == design => format!("{says} that is true: no smaller set is enough."),
            Some(n) => format!("{says} a thief needs {}.", word(n)),
            None => format!("{says} not even {} are enough.", word(up_to)),
        }
    }
}

fn add_key(units: &mut Vec<Unit>, id: &str, key: &crate::spec::Key) {
    let title = |name: &str| format!("{} key", name.replace('_', " "));
    if let Some(u) = units.iter_mut().find(|u| u.id == id) {
        u.names.push(key.name.clone());
        u.powers = u.powers.union(key.powers);
        if u.holder != key.holder {
            u.holder = format!("{}, {}", u.holder, key.holder);
        }
        return;
    }
    units.push(Unit {
        id: id.to_string(),
        kind: UnitKind::Key,
        title: title(id),
        names: vec![key.name.clone()],
        files: vec![id.to_string()],
        holder: key.holder.clone(),
        signers: Vec::new(),
        powers: key.powers,
    });
}

fn cap_text(what: &str, cap: Option<crate::model::Cap>) -> String {
    match cap {
        Some(c) => format!("{what}, {} in {} h", thousands(c.amount), c.hours),
        None => what.to_string(),
    }
}

pub fn clock(minutes: u32) -> String {
    format!("{}:{:02}", minutes / 60, minutes % 60)
}

fn span(minutes: u32) -> String {
    match (minutes / 60, minutes % 60) {
        (0, m) => format!("{m} min"),
        (h, 0) => format!("{h} h"),
        (h, m) => format!("{h} h {m} min"),
    }
}

/// More than all tokens of the sample together: shows that no cap is left.
pub const ANY_AMOUNT: u64 = 1_000_000_000;

fn tell_move(rules: &Rules, m: Move, price_before: u16) -> Vec<(String, String, Action, Option<Power>)> {
    let cap = |c: Option<crate::model::Cap>| c.map_or(String::new(), |c| format!("cap {} in {} h", thousands(c.amount), c.hours));
    let one = |text: String, rule: String, action: Action, power: Option<Power>| vec![(text, rule, action, power)];
    match m {
        Move::Approve => one("Put the thief's own account on the list of approved accounts.".into(), "The allowlist takes effect at once".into(), Action::Approve, Some(Power::Approve)),
        Move::Mint(a) | Move::MintForCustomer(a) => one(format!("Create {} tokens in the thief's account. No bond stands behind them.", thousands(a)), format!("Mint: {}", cap(rules.mint)), Action::Mint { amount: a }, Some(Power::Mint)),
        Move::Redeem(a) => one(format!("Destroy {} tokens of customers and name the thief as the one who is paid.", thousands(a)), format!("Redeem: {}. Tokens and bonds fall together, so the comparison matches", cap(rules.redeem)), Action::Redeem { amount: a }, Some(Power::Redeem)),
        Move::Swap(a) => {
            let (c, below) = rules.swap.map_or((None, 0), |s| (Some(s.0), s.1));
            let quote = (u32::from(price_before) * u32::from(100 - below)).div_ceil(100) as u16;
            one(format!("Sign a quote and take {} tokens from stock for {}.", thousands(a), thousands(paid(a, quote))), format!("Swap: {}, at most {below} % under the price", cap(c)), Action::Swap { amount: a, price: quote }, Some(Power::Swap))
        }
        Move::Window(a) => one(format!("Buy {} tokens in the public window for {}. The rest has no bond.", thousands(a), thousands(paid(a, price_before))), format!("Window: anyone who pays the price, {}", cap(rules.window)), Action::Window { amount: a }, None),
        Move::Publish(p) => one(format!("Publish a price of {}.", price_text(p)), format!("Price: {} % a step, every {} h, counts after {} h", rules.price.step_percent, rules.price.every_hours, rules.price.waits_hours), Action::Publish { price: p }, Some(Power::Price)),
        Move::Emergency(p) => {
            let e = rules.emergency.unwrap_or(crate::model::Emergency { signatures: 1, lowest: 1 });
            let what = if p == TRUE_PRICE { "the true price again".to_string() } else { format!("an emergency price of {}", price_text(p)) };
            let mut out = Vec::new();
            for signer in 1..=e.signatures {
                let (word, power) = if signer == 1 { ("first", Power::Emergency1) } else { ("second", Power::Emergency2) };
                out.push((format!("Sign {what} as the {word} signer."), format!("This key is the {word} signer"), Action::SignPrice { price: p, signer }, Some(power)));
            }
            out.push((format!("Send {what} to the ledger with {}.", if e.signatures == 1 { "the signature" } else { "both signatures" }), format!("Emergency price: {}, takes effect at once, not under {}", if e.signatures == 1 { "one signature" } else { "two signatures" }, price_text(e.lowest)), Action::SendPrice { price: p }, None));
            out
        }
        Move::Stop => one("Pause the ledger.".into(), "This key may pause".into(), Action::Stop, Some(Power::Stop)),
        Move::Start => one("Start the ledger again.".into(), "The key that may pause may also start again".into(), Action::Start, Some(Power::Start)),
        Move::FalseMatch => one("Report that tokens and bonds match, which ends the watcher's pause.".into(), "The watcher's key ends the watcher's pause".into(), Action::FalseMatch, Some(Power::Compare)),
        Move::Queue => one("Queue an admin change that gives the thief every role without caps.".into(), format!("Admin: every change waits {} h", rules.admin_waits.unwrap_or(0)), Action::Queue, Some(Power::Admin)),
        Move::Execute => vec![
            ("Put the admin change into force.".into(), format!("It waited {} h and nobody cancelled it", rules.admin_waits.unwrap_or(0)), Action::Execute, Some(Power::Admin)),
            (format!("Create any number of tokens, here {}.", thousands(ANY_AMOUNT)), "No cap is left".into(), Action::Mint { amount: ANY_AMOUNT }, Some(Power::Admin)),
        ],
    }
}
