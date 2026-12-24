//! The rules of the ledger and its alarms, as the search sees them. docs/MODEL.md explains them.
use serde::{Serialize, Serializer};

/// The true price of one token, in hundredths of a percent.
pub const TRUE_PRICE: u16 = 10_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub enum Power {
    Mint,
    Redeem,
    Approve,
    Price,
    Emergency1,
    Emergency2,
    Stop,
    Start,
    Admin,
    Swap,
    Compare,
}

impl Power {
    pub const ALL: [Power; 11] = [
        Power::Mint,
        Power::Redeem,
        Power::Approve,
        Power::Price,
        Power::Emergency1,
        Power::Emergency2,
        Power::Stop,
        Power::Start,
        Power::Admin,
        Power::Swap,
        Power::Compare,
    ];

    pub fn word(self) -> &'static str {
        match self {
            Power::Mint => "mint",
            Power::Redeem => "redeem",
            Power::Approve => "approve",
            Power::Price => "price",
            Power::Emergency1 => "emergency-price-1",
            Power::Emergency2 => "emergency-price-2",
            Power::Stop => "stop",
            Power::Start => "start",
            Power::Admin => "admin",
            Power::Swap => "swap",
            Power::Compare => "compare",
        }
    }

    pub fn from_word(word: &str) -> Option<Power> {
        Power::ALL.into_iter().find(|p| p.word() == word)
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Powers(u16);

impl Powers {
    pub fn with(self, p: Power) -> Powers {
        Powers(self.0 | 1 << p as u16)
    }
    pub fn without(self, p: Power) -> Powers {
        Powers(self.0 & !(1 << p as u16))
    }
    pub fn union(self, other: Powers) -> Powers {
        Powers(self.0 | other.0)
    }
    pub fn has(self, p: Power) -> bool {
        self.0 & (1 << p as u16) != 0
    }
    pub fn of(list: &[Power]) -> Powers {
        list.iter().fold(Powers::default(), |a, p| a.with(*p))
    }
    pub fn iter(self) -> impl Iterator<Item = Power> {
        Power::ALL.into_iter().filter(move |p| self.has(*p))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Cap {
    pub amount: u64,
    pub hours: u16,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PriceRule {
    pub step_percent: u16,
    pub every_hours: u16,
    pub waits_hours: u16,
    pub max_age_hours: u16,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Emergency {
    pub signatures: u8,
    pub lowest: u16,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Rules {
    pub hours: u16,
    pub mint: Option<Cap>,
    pub redeem: Option<Cap>,
    pub swap: Option<(Cap, u16)>,
    pub window: Option<Cap>,
    pub price: PriceRule,
    pub emergency: Option<Emergency>,
    pub admin_waits: Option<u16>,
    pub compare_minutes: Option<u32>,
    /// None: admin changes are not announced, so nobody cancels them.
    pub cancelled_within: Option<u16>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Loss {
    Amount(u64),
    NoLimit,
}

impl Loss {
    pub const ZERO: Loss = Loss::Amount(0);
    pub fn plus(self, more: u64) -> Loss {
        match self {
            Loss::Amount(a) => Loss::Amount(a.saturating_add(more)),
            Loss::NoLimit => Loss::NoLimit,
        }
    }
}

impl std::fmt::Display for Loss {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Loss::NoLimit => f.write_str("no limit"),
            Loss::Amount(a) => f.write_str(&thousands(*a)),
        }
    }
}

/// A number, or the words "no limit".
impl Serialize for Loss {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        match self {
            Loss::Amount(a) => s.serialize_u64(*a),
            Loss::NoLimit => s.serialize_str("no limit"),
        }
    }
}

pub fn thousands(n: u64) -> String {
    let digits = n.to_string();
    let mut out = String::new();
    for (i, c) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i).is_multiple_of(3) {
            out.push(',');
        }
        out.push(c);
    }
    out
}
