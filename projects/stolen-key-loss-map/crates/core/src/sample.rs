//! The invented system in `sample/`: its description, its plans and five changes to it.
use crate::report::Design;
use serde::Serialize;

pub const DESCRIPTION: &str = include_str!("../../../sample/lossmap.toml");
pub const DEPLOYED: &str = include_str!("../../../sample/terraform/plan.json");
pub const FIXED: &str = include_str!("../../../sample/changes/fix-second-signature/plan.json");
pub const FIX_DIFF: &str = include_str!("../../../sample/changes/fix-second-signature/change.diff");

#[derive(Debug, Clone, Copy, Serialize)]
pub struct ChangeRequest {
    pub id: &'static str,
    pub title: &'static str,
    /// What the agent wrote about its change.
    pub says: &'static str,
    pub diff: &'static str,
    #[serde(skip)]
    pub plan: &'static str,
}

macro_rules! change {
    ($id:literal, $title:literal, $says:literal) => {
        ChangeRequest {
            id: $id,
            title: $title,
            says: $says,
            diff: include_str!(concat!("../../../sample/changes/", $id, "/change.diff")),
            plan: include_str!(concat!("../../../sample/changes/", $id, "/plan.json")),
        }
    };
}

pub const CHANGES: [ChangeRequest; 5] = [
    change!("1-one-key-for-two-roles", "Remove a KMS key we do not need", "The allowlist can sign with the mint key. Saves one KMS key and one role."),
    change!("2-ci-role-may-sign", "Fix the flaky deploy", "The deploy failed when it could not sign its note. Now the CI role may sign."),
    change!("3-short-wait-for-tests", "Shorter waiting time for the test network", "Tests waited two days for an admin change. One hour is enough there."),
    change!("4-higher-daily-cap", "Raise the daily payout cap", "Payouts at the end of the quarter reach the cap."),
    change!("5-rename-a-module", "Rename the module for ledger limits", "The name says what it does. No resource changes."),
];

pub fn deployed() -> Result<Design, String> {
    Design::read(DESCRIPTION, Some(DEPLOYED))
}

pub fn fixed() -> Result<Design, String> {
    Design::read(DESCRIPTION, Some(FIXED))
}
