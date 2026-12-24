//! Tries every sequence of moves open to a thief. The four shortcuts, and why they lose nothing, are in
//! docs/MODEL.md; `Mode::Plain` has none of them and is there to check that claim.
use crate::model::{Loss, Power, Powers, Rules, TRUE_PRICE};
use std::cmp::Reverse;
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Move {
    Approve,
    Mint(u64),
    MintForCustomer(u64),
    Redeem(u64),
    Swap(u64),
    Window(u64),
    Publish(u16),
    Emergency(u16),
    Stop,
    Start,
    FalseMatch,
    Queue,
    Execute,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    Fast,
    /// Every amount that is a multiple of `grain`. Caps of at most 15 grains and 8 hours.
    /// `prices` are tried next to the largest and half steps.
    Plain { grain: u64, prices: &'static [u16] },
}

#[derive(Debug, Clone)]
pub struct Found {
    pub loss: Loss,
    pub moves: Vec<(u16, Move)>,
    pub states: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Paused {
    No,
    ByWatcher,
    ByPerson,
}

const MINT: usize = 0;
const REDEEM: usize = 1;
const SWAP: usize = 2;
const WINDOW: usize = 3;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct State {
    pub hour: u16,
    pub approved: bool,
    pub paused: Paused,
    pub queued: Option<u16>,
    pub price: u16,
    pub age: u16,
    pub pending: Option<(u16, u16)>,
    pub next_price_in: u16,
    /// Hours until the whole cap is free again, after it was used in full.
    free_in: [u16; 4],
    /// Plain search only: grains used in each of the last eight hours, four bits an hour.
    recent: [u32; 4],
    pub loose: bool,
}

/// What the company's own processes did in the hour that passed. Minutes count from the start.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reaction {
    Paused { minute: u32 },
    ChangeCancelled,
    PriceTooOld,
}

pub fn paid(amount: u64, price: u16) -> u64 {
    (amount * u64::from(price)).div_ceil(u64::from(TRUE_PRICE))
}

pub struct Machine<'a> {
    pub rules: &'a Rules,
    pub powers: Powers,
    /// Prices from which the true one can be reached again in 0, 1, 2... steps. With a true price
    /// the next comparison matches, and the watcher ends its own pause.
    way_back: Vec<u16>,
    grain: Option<u64>,
}

impl<'a> Machine<'a> {
    pub fn new(rules: &'a Rules, powers: Powers) -> Machine<'a> {
        let mut m = Machine { rules, powers, way_back: Vec::new(), grain: None };
        if rules.compare_minutes.is_some() && powers.has(Power::Price) && powers.has(Power::Swap) && rules.price.step_percent > 0 {
            let mut to = TRUE_PRICE;
            for _ in 0..rules.hours {
                m.way_back.push(to);
                to = (1..=to).find(|p| p + m.step(*p) >= to).unwrap_or(to);
            }
            m.way_back.dedup();
        }
        m
    }

    /// Can the thief make the price true again before the next comparison?
    fn can_undo_price(&self) -> bool {
        self.has_emergency() || !self.way_back.is_empty()
    }

    pub fn start(&self) -> State {
        State {
            hour: 0,
            approved: false,
            paused: Paused::No,
            queued: None,
            price: TRUE_PRICE,
            age: 0,
            pending: None,
            next_price_in: 0,
            free_in: [0; 4],
            recent: [0; 4],
            loose: false,
        }
    }

    fn cap(&self, channel: usize) -> Option<crate::model::Cap> {
        match channel {
            MINT => self.rules.mint,
            REDEEM => self.rules.redeem,
            SWAP => self.rules.swap.map(|s| s.0),
            _ => self.rules.window,
        }
    }

    fn step(&self, price: u16) -> u16 {
        (u32::from(price) * u32::from(self.rules.price.step_percent) / 100) as u16
    }

    fn quote(&self, price: u16) -> u16 {
        let below = self.rules.swap.map_or(0, |s| s.1);
        (u32::from(price) * u32::from(100 - below)).div_ceil(100) as u16
    }

    fn has_emergency(&self) -> bool {
        self.rules.emergency.is_some_and(|e| {
            self.powers.has(Power::Emergency1) && (e.signatures == 1 || self.powers.has(Power::Emergency2))
        })
    }

    fn change_can_pass(&self) -> bool {
        self.powers.has(Power::Admin)
            && self.rules.admin_waits.is_some_and(|w| self.rules.cancelled_within.is_none_or(|c| w <= c))
    }

    fn fresh(&self, s: &State) -> bool {
        s.price == TRUE_PRICE || s.age <= self.rules.price.max_age_hours
    }

    /// The state after a move and what the thief gained, or None when a rule refuses it.
    pub fn apply(&self, s: &State, m: Move) -> Option<(State, u64)> {
        let mut n = *s;
        let p = self.powers;
        let open = s.paused == Paused::No;
        let gain = match m {
            Move::Approve => {
                if !p.has(Power::Approve) || s.approved {
                    return None;
                }
                n.approved = true;
                0
            }
            Move::Mint(a) => {
                if !p.has(Power::Mint) || !s.approved || !open {
                    return None;
                }
                self.take(&mut n, MINT, a)?;
                n.loose = true;
                a
            }
            Move::MintForCustomer(a) => {
                if !p.has(Power::Mint) || !open {
                    return None;
                }
                self.take(&mut n, MINT, a)?;
                n.loose = true;
                0
            }
            Move::Redeem(a) => {
                if !p.has(Power::Redeem) || !open {
                    return None;
                }
                self.take(&mut n, REDEEM, a)?;
                a
            }
            Move::Swap(a) => {
                if !p.has(Power::Swap) || !open || !self.fresh(s) {
                    return None;
                }
                self.take(&mut n, SWAP, a)?;
                a.saturating_sub(paid(a, self.quote(s.price)))
            }
            Move::Window(a) => {
                if !open || !self.fresh(s) {
                    return None;
                }
                self.take(&mut n, WINDOW, a)?;
                let gain = a.saturating_sub(paid(a, s.price));
                n.loose |= gain > 0;
                gain
            }
            Move::Publish(price) => {
                if !p.has(Power::Price) || s.pending.is_some() {
                    return None;
                }
                if price == s.price {
                    n.age = 0;
                } else {
                    if s.next_price_in > 0 || price == 0 || s.price.abs_diff(price) > self.step(s.price) {
                        return None;
                    }
                    n.next_price_in = self.rules.price.every_hours;
                    if self.rules.price.waits_hours == 0 {
                        (n.price, n.age) = (price, 0);
                    } else {
                        n.pending = Some((price, self.rules.price.waits_hours));
                    }
                }
                0
            }
            Move::Emergency(price) => {
                let e = self.rules.emergency?;
                if !self.has_emergency() || price < e.lowest || price > 2 * TRUE_PRICE {
                    return None;
                }
                (n.price, n.age, n.pending) = (price, 0, None);
                0
            }
            Move::Stop => {
                if !p.has(Power::Stop) || s.paused == Paused::ByPerson {
                    return None;
                }
                n.paused = Paused::ByPerson;
                0
            }
            Move::Start => {
                if !p.has(Power::Start) || open {
                    return None;
                }
                n.paused = Paused::No;
                0
            }
            Move::FalseMatch => {
                if !p.has(Power::Compare) || s.paused != Paused::ByWatcher {
                    return None;
                }
                n.paused = Paused::No;
                0
            }
            Move::Queue => {
                if !p.has(Power::Admin) || s.queued.is_some() {
                    return None;
                }
                n.queued = Some(0);
                0
            }
            Move::Execute => {
                if s.queued? < self.rules.admin_waits? {
                    return None;
                }
                0
            }
        };
        Some((n, gain))
    }

    fn take(&self, n: &mut State, channel: usize, amount: u64) -> Option<()> {
        let cap = self.cap(channel)?;
        if amount == 0 {
            return None;
        }
        if let Some(grain) = self.grain {
            let units: u32 = (0..cap.hours).map(|h| n.recent[channel] >> (4 * h) & 15).sum();
            if u64::from(units) * grain + amount > cap.amount {
                return None;
            }
            n.recent[channel] += (amount / grain) as u32;
        } else {
            if n.free_in[channel] > 0 || amount != cap.amount {
                return None;
            }
            n.free_in[channel] = cap.hours;
        }
        Some(())
    }

    /// One hour passes: prices come into force, caps return, the comparison and people act.
    pub fn pass_hour(&self, s: &State) -> (State, Vec<Reaction>) {
        let mut n = *s;
        let mut events = Vec::new();
        let from = u32::from(s.hour) * 60;
        n.hour += 1;
        for c in 0..4 {
            n.free_in[c] = n.free_in[c].saturating_sub(1);
            let keep = self.cap(c).map_or(0, |cap| u32::from(cap.hours));
            n.recent[c] = if keep == 0 { 0 } else { n.recent[c] << 4 & (((1u64 << (4 * keep.min(8))) - 1) as u32) };
        }
        n.next_price_in = n.next_price_in.saturating_sub(1);
        n.age = if n.price == TRUE_PRICE { 0 } else { (n.age + 1).min(self.rules.price.max_age_hours + 1) };
        let grew_old = s.price != TRUE_PRICE && self.fresh(s) && !self.fresh(&n);
        match n.pending {
            Some((price, 1)) => (n.price, n.age, n.pending) = (price, 0, None),
            Some((price, h)) => n.pending = Some((price, h - 1)),
            None => {}
        }
        if let Some(every) = self.rules.compare_minutes {
            let first = (from / every + 1) * every;
            if first <= from + 60 {
                let wrong = s.loose || s.price != TRUE_PRICE || s.pending.is_some_and(|(p, _)| p != TRUE_PRICE);
                if wrong && n.paused == Paused::No {
                    n.paused = Paused::ByWatcher;
                    events.push(Reaction::Paused { minute: first });
                } else if !wrong && n.paused == Paused::ByWatcher {
                    n.paused = Paused::No;
                }
            }
        }
        if grew_old {
            events.push(Reaction::PriceTooOld);
        }
        if let Some(d) = n.queued {
            n.queued = Some(d + 1);
            if self.rules.cancelled_within.is_some_and(|c| d + 1 > c) {
                n.queued = None;
                events.push(Reaction::ChangeCancelled);
            }
        }
        (n, events)
    }

    fn full_moves(&self, s: &State) -> Vec<Move> {
        let p = self.powers;
        let whole = |c: usize| self.cap(c).map_or(0, |cap| cap.amount);
        let mut out = Vec::with_capacity(8);
        // Nothing is worse than "no limit", so once a change can come through no other move matters.
        if self.change_can_pass() && self.rules.admin_waits.is_some_and(|w| w < self.rules.hours) {
            return vec![Move::Queue, Move::Execute];
        }
        // "Take now": this move gains, costs nothing else and cannot gain more later.
        let redeem = Move::Redeem(whole(REDEEM));
        if self.apply(s, redeem).is_some() {
            return vec![redeem];
        }
        let settled = self.price_cannot_fall(s.price);
        for m in [Move::Swap(whole(SWAP)), Move::Window(whole(WINDOW))] {
            if let Some((_, gain)) = self.apply(s, m) {
                if gain > 0 {
                    let rings_nothing_new = matches!(m, Move::Swap(_))
                        || s.loose
                        || self.rules.compare_minutes.is_none()
                        || !self.can_undo_price();
                    if settled && rings_nothing_new {
                        return vec![m];
                    }
                    out.push(m);
                }
            }
        }
        if p.has(Power::Mint) && p.has(Power::Approve) {
            let mint = Move::Mint(whole(MINT));
            if self.apply(s, mint).is_some() && (s.loose || self.rules.compare_minutes.is_none()) {
                return vec![mint];
            }
            out.push(Move::Approve);
            out.push(mint);
        }
        if p.has(Power::Price) {
            let lower = s.price - self.step(s.price);
            if lower < s.price {
                out.push(Move::Publish(lower));
            }
            if !s.loose {
                let near = |q: &&u16| **q != s.price && **q != lower && s.price.abs_diff(**q) <= self.step(s.price);
                out.extend(self.way_back.iter().filter(near).map(|q| Move::Publish(*q)));
            }
        }
        if !self.fresh(s) {
            out.push(Move::Publish(s.price));
        }
        if self.has_emergency() {
            if let Some(e) = self.rules.emergency {
                if s.price > e.lowest || !self.fresh(s) {
                    out.push(Move::Emergency(e.lowest));
                }
                if s.price != TRUE_PRICE && !s.loose && p.has(Power::Swap) && self.rules.compare_minutes.is_some() {
                    out.push(Move::Emergency(TRUE_PRICE));
                }
            }
        }
        out.push(if p.has(Power::Start) { Move::Start } else { Move::FalseMatch });
        out
    }

    fn plain_moves(&self, s: &State, grain: u64, prices: &[u16]) -> Vec<Move> {
        let mut out = vec![Move::Approve, Move::Stop, Move::Start, Move::FalseMatch, Move::Queue, Move::Execute];
        let amounts = |c: usize| (1..=self.cap(c).map_or(0, |cap| cap.amount / grain)).map(move |a| a * grain);
        out.extend(amounts(MINT).flat_map(|a| [Move::Mint(a), Move::MintForCustomer(a)]));
        out.extend(amounts(REDEEM).map(Move::Redeem));
        out.extend(amounts(SWAP).map(Move::Swap));
        out.extend(amounts(WINDOW).map(Move::Window));
        let step = self.step(s.price);
        out.extend([s.price - step, s.price - step / 2, s.price, s.price + step].map(Move::Publish));
        out.extend(prices.iter().filter(|p| s.price.abs_diff(**p) <= step).map(|p| Move::Publish(*p)));
        if let Some(e) = self.rules.emergency {
            out.extend([e.lowest, (e.lowest + TRUE_PRICE) / 2, TRUE_PRICE, 2 * TRUE_PRICE].map(Move::Emergency));
        }
        out
    }

    fn price_cannot_fall(&self, price: u16) -> bool {
        let by_step = self.powers.has(Power::Price) && self.step(price) > 0;
        let by_emergency = self.has_emergency() && self.rules.emergency.is_some_and(|e| price > e.lowest);
        !by_step && !by_emergency
    }

    /// The most that every cap could still bring, and at least how many moves and hours that takes.
    fn best_case(&self, s: &State) -> (Loss, u32, u32) {
        let p = self.powers;
        let last = self.rules.hours - 1;
        if self.change_can_pass() {
            let waits = self.rules.admin_waits.unwrap_or(0);
            let (more, moves) = match s.queued {
                Some(d) => (waits.saturating_sub(d), 1),
                None => (waits, 2),
            };
            if s.hour + more <= last {
                return (Loss::NoLimit, moves, 0);
            }
        }
        let mut lowest = s.pending.map_or(s.price, |(q, _)| q.min(s.price));
        if self.has_emergency() {
            lowest = lowest.min(self.rules.emergency.map_or(lowest, |e| e.lowest));
        }
        let steps_every = if p.has(Power::Price) { self.rules.price.every_hours.max(self.rules.price.waits_hours) } else { 0 };
        let (mut total, mut moves, mut hours) = (0u64, 0u32, 0u32);
        let mut most_uses = 0u32;
        for c in 0..4 {
            let Some(cap) = self.cap(c) else { continue };
            let uses_before = moves;
            let usable = match c {
                MINT => p.has(Power::Mint) && p.has(Power::Approve),
                REDEEM => p.has(Power::Redeem),
                SWAP => p.has(Power::Swap),
                _ => true,
            };
            if !usable {
                continue;
            }
            let gain_at = |price: u16, amount: u64| match c {
                SWAP => amount.saturating_sub(paid(amount, self.quote(price))),
                WINDOW => amount.saturating_sub(paid(amount, price)),
                _ => amount,
            };
            let mut price = lowest;
            let mut next_step = s.hour + s.next_price_in + self.rules.price.waits_hours;
            let mut earliest = u32::from(s.hour + s.free_in[c]);
            let mut use_at = |hour: u16, amount: u64| {
                while steps_every > 0 && next_step <= hour {
                    next_step += steps_every;
                    price -= self.step(price);
                }
                let gain = gain_at(price, amount);
                if gain > 0 {
                    total += gain;
                    moves += 1;
                    hours += earliest;
                }
                earliest += u32::from(cap.hours);
            };
            // A later use can meet a lower price, so each use is priced as late as its count allows.
            let mut hour = s.hour + s.free_in[c];
            if hour <= last {
                hour += (last - hour) % cap.hours;
            }
            while hour <= last {
                use_at(hour, cap.amount);
                hour += cap.hours;
            }
            let uses = moves - uses_before;
            most_uses = most_uses.max(uses);
            if c == MINT && uses > 0 && !s.approved {
                moves += 1;
            }
        }
        // With a loose token every hour ends paused, so each later hour of use needs a start of its own.
        if s.loose && self.rules.compare_minutes.is_some_and(|c| c <= 60) {
            moves += most_uses.saturating_sub(u32::from(s.paused == Paused::No));
        }
        (Loss::Amount(total), moves, hours)
    }

    /// A simple attack: from hour `from` use every cap, but ring an alarm only from hour `loud_from`.
    /// `sink`: set the emergency price first and let the small steps lower it further.
    fn simple_attack(&self, from: u16, loud_from: u16, sink: bool) -> Rank {
        let mut s = self.start();
        let (mut loss, mut count, mut hours) = (Loss::ZERO, 0u32, 0u32);
        let mut go = |s: &mut State, m: Move| -> bool {
            match self.apply(s, m) {
                Some((n, gain)) => {
                    *s = n;
                    loss = loss.plus(gain);
                    count += 1;
                    hours += u32::from(s.hour);
                    true
                }
                None => false,
            }
        };
        for hour in 0..self.rules.hours {
            if let Some(e) = self.rules.emergency.filter(|_| sink && hour == 0) {
                go(&mut s, Move::Emergency(e.lowest));
            }
            let step = s.price - self.step(s.price);
            if step < s.price && (sink || !self.has_emergency()) {
                go(&mut s, Move::Publish(step));
            }
            if hour >= from {
                let mints = hour >= loud_from && self.powers.has(Power::Mint) && self.powers.has(Power::Approve);
                let undo = hour < loud_from && self.has_emergency();
                let ready = |s: &State, c: usize| s.free_in[c] == 0 && self.cap(c).is_some() && !(c == WINDOW && undo);
                let low = |s: &State| self.has_emergency() || s.price < TRUE_PRICE;
                let wants = ready(&s, REDEEM) && self.powers.has(Power::Redeem)
                    || ready(&s, SWAP) && self.powers.has(Power::Swap)
                    || ready(&s, WINDOW) && low(&s)
                    || ready(&s, MINT) && mints;
                if wants {
                    if s.paused != Paused::No && !go(&mut s, Move::Start) {
                        go(&mut s, Move::FalseMatch);
                    }
                    if let Some(e) = self.rules.emergency {
                        let priced = ready(&s, SWAP) && self.powers.has(Power::Swap) || ready(&s, WINDOW);
                        let refresh = self.powers.has(Power::Price) && s.pending.is_none();
                        if priced && (s.price > e.lowest || !self.fresh(&s) && !refresh) {
                            go(&mut s, Move::Emergency(e.lowest));
                        }
                    }
                    if !self.fresh(&s) {
                        let same = s.price;
                        go(&mut s, Move::Publish(same));
                    }
                    for c in 0..4 {
                        let amount = self.cap(c).map_or(0, |cap| cap.amount);
                        match c {
                            MINT if mints && amount > 0 => {
                                go(&mut s, Move::Approve);
                                go(&mut s, Move::Mint(amount));
                            }
                            REDEEM => {
                                go(&mut s, Move::Redeem(amount));
                            }
                            SWAP => {
                                go(&mut s, Move::Swap(amount));
                            }
                            WINDOW if s.price < TRUE_PRICE && !undo => {
                                go(&mut s, Move::Window(amount));
                            }
                            _ => {}
                        }
                    }
                    if undo && s.price != TRUE_PRICE {
                        go(&mut s, Move::Emergency(TRUE_PRICE));
                    }
                }
            }
            s = self.pass_hour(&s).0;
        }
        (loss, Reverse(count), Reverse(hours))
    }

    /// The best of the simple attacks. Each is a real attack, so it is a floor for the answer.
    #[doc(hidden)]
    pub fn floor(&self) -> Rank {
        let last = self.rules.hours - 1;
        let mut best = (Loss::ZERO, Reverse(0), Reverse(0));
        if let Some(w) = self.rules.admin_waits.filter(|w| self.change_can_pass() && *w <= last) {
            return (Loss::NoLimit, Reverse(2), Reverse(u32::from(w)));
        }
        for from in 0..=last {
            for loud_from in [from, last] {
                best = best.max(self.simple_attack(from, loud_from, false)).max(self.simple_attack(from, loud_from, true));
            }
        }
        best
    }
}

/// FxHash: the standard hasher takes half of the search time.
#[derive(Default)]
struct Fast(u64);
impl Hasher for Fast {
    fn finish(&self) -> u64 {
        self.0 ^ (self.0 >> 29)
    }
    fn write(&mut self, bytes: &[u8]) {
        for b in bytes {
            self.write_u64(u64::from(*b));
        }
    }
    fn write_u64(&mut self, v: u64) {
        self.0 = (self.0.rotate_left(5) ^ v).wrapping_mul(0x517c_c1b7_2722_0a95);
    }
    fn write_u8(&mut self, v: u8) {
        self.write_u64(u64::from(v));
    }
    fn write_u16(&mut self, v: u16) {
        self.write_u64(u64::from(v));
    }
    fn write_u32(&mut self, v: u32) {
        self.write_u64(u64::from(v));
    }
    fn write_usize(&mut self, v: usize) {
        self.write_u64(v as u64);
    }
    fn write_isize(&mut self, v: isize) {
        self.write_u64(v as u64);
    }
}

/// Higher loss, then fewer moves, then earlier hours.
pub type Rank = (Loss, Reverse<u32>, Reverse<u32>);

type Layer = HashMap<State, u32, BuildHasherDefault<Fast>>;

/// How a state was reached: better is a higher loss, then fewer moves, then earlier hours.
#[derive(Clone, Copy)]
struct Node {
    loss: Loss,
    moves: u32,
    hours: u32,
    parent: u32,
    by: Option<(u16, Move)>,
}

impl Node {
    fn rank(&self) -> Rank {
        (self.loss, Reverse(self.moves), Reverse(self.hours))
    }
}

/// Drops the powers that cannot matter for these rules, so that equal questions are asked once.
pub fn useful(rules: &Rules, powers: Powers) -> Powers {
    let mut p = powers.without(Power::Stop);
    let m = Machine::new(rules, powers);
    if !m.change_can_pass() {
        p = p.without(Power::Admin);
    }
    if rules.mint.is_none() || !p.has(Power::Mint) || !p.has(Power::Approve) {
        p = p.without(Power::Mint).without(Power::Approve);
    }
    if !m.has_emergency() {
        p = p.without(Power::Emergency1).without(Power::Emergency2);
    }
    if p.has(Power::Start) {
        p = p.without(Power::Compare);
    }
    // A price that waits is seen by a comparison before it counts, and only a restart gets past that.
    let seen_first = rules.price.waits_hours >= 1 && rules.compare_minutes.is_some_and(|c| c <= 60);
    if seen_first && !m.has_emergency() && !p.has(Power::Start) && !p.has(Power::Compare) {
        p = p.without(Power::Price);
    }
    if p.without(Power::Start).without(Power::Compare) == Powers::default() {
        p = Powers::default();
    }
    p
}

pub fn search(rules: &Rules, powers: Powers, budget: u64) -> Result<Found, String> {
    search_in(Mode::Fast, rules, powers, budget)
}

pub fn search_in(mode: Mode, rules: &Rules, powers: Powers, budget: u64) -> Result<Found, String> {
    let powers = if mode == Mode::Fast { useful(rules, powers) } else { powers };
    let mut machine = Machine::new(rules, powers);
    if let Mode::Plain { grain, .. } = mode {
        machine.grain = Some(grain);
    }
    let floor = if mode == Mode::Fast { machine.floor() } else { (Loss::ZERO, Reverse(u32::MAX), Reverse(u32::MAX)) };

    let mut nodes = vec![Node { loss: Loss::ZERO, moves: 0, hours: 0, parent: 0, by: None }];
    let mut layer = Layer::default();
    layer.insert(machine.start(), 0);
    let mut states = 0u64;
    let mut best = 0u32;

    for hour in 0..rules.hours {
        let mut open: Vec<State> = layer.keys().copied().collect();
        while let Some(state) = open.pop() {
            let at = layer[&state];
            let node = nodes[at as usize];
            let moves = match mode {
                Mode::Fast => machine.full_moves(&state),
                Mode::Plain { grain, prices } => machine.plain_moves(&state, grain, prices),
            };
            for m in moves {
                let Some((next, gain)) = machine.apply(&state, m) else { continue };
                let loss = if m == Move::Execute { Loss::NoLimit } else { node.loss.plus(gain) };
                let new = Node { loss, moves: node.moves + 1, hours: node.hours + u32::from(hour), parent: at, by: Some((hour, m)) };
                if new.rank() > nodes[best as usize].rank() {
                    nodes.push(new);
                    best = (nodes.len() - 1) as u32;
                }
                if m == Move::Execute || (mode == Mode::Fast && hopeless(&machine, &next, &new, floor)) {
                    continue;
                }
                match layer.get(&next) {
                    Some(old) if nodes[*old as usize].rank() >= new.rank() => {}
                    _ => {
                        nodes.push(new);
                        layer.insert(next, (nodes.len() - 1) as u32);
                        open.push(next);
                    }
                }
            }
            if nodes.len() as u64 > budget.saturating_mul(4) {
                return Err(too_big(budget));
            }
        }
        states += layer.len() as u64;
        if states > budget {
            return Err(too_big(budget));
        }
        if hour + 1 == rules.hours {
            break;
        }
        let mut next_layer = Layer::with_capacity_and_hasher(layer.len(), BuildHasherDefault::default());
        for (state, at) in &layer {
            let (next, _) = machine.pass_hour(state);
            if mode == Mode::Fast && hopeless(&machine, &next, &nodes[*at as usize], floor) {
                continue;
            }
            let better = next_layer.get(&next).is_none_or(|old: &u32| nodes[*old as usize].rank() < nodes[*at as usize].rank());
            if better {
                next_layer.insert(next, *at);
            }
        }
        layer = next_layer;
    }

    let mut moves = Vec::new();
    let mut at = best;
    while let Some(by) = nodes[at as usize].by {
        moves.push(by);
        at = nodes[at as usize].parent;
    }
    moves.reverse();
    Ok(Found { loss: nodes[best as usize].loss, moves, states })
}

fn too_big(budget: u64) -> String {
    format!(
        "more than {} states for one thief, so the search stops here. Use fewer powers on one key, or fewer hours",
        crate::model::thousands(budget)
    )
}

fn hopeless(machine: &Machine, state: &State, node: &Node, floor: Rank) -> bool {
    let (more, moves, hours) = machine.best_case(state);
    let most = match (node.loss, more) {
        (Loss::Amount(a), Loss::Amount(b)) => Loss::Amount(a.saturating_add(b)),
        _ => Loss::NoLimit,
    };
    (most, Reverse(node.moves + moves), Reverse(node.hours + hours)) < floor
}
