//! The six systems worked out by hand in docs/MODEL.md.
use lossmap_core::model::{Loss, Powers};
use lossmap_core::search::search;
use lossmap_core::spec::Description;

const BUDGET: u64 = 1_000_000;

fn describe(text: &str) -> Description {
    Description::parse(text, &[]).expect("a valid description")
}

/// Loss and number of moves for the named keys together.
fn with(d: &Description, names: &[&str]) -> (Loss, usize) {
    let powers = d.keys.iter().filter(|k| names.contains(&k.name.as_str())).fold(Powers::default(), |a, k| a.union(k.powers));
    let found = search(&d.rules, powers, BUDGET).expect("a small search");
    (found.loss, found.moves.len())
}

fn amount(n: u64, moves: usize) -> (Loss, usize) {
    (Loss::Amount(n), moves)
}

#[test]
fn a_cap_that_comes_back() {
    let d = describe(include_str!("tiny/1-cap.toml"));
    assert_eq!(with(&d, &["payout"]), amount(30, 3));
}

#[test]
fn two_keys_and_an_alarm_that_works() {
    let d = describe(include_str!("tiny/2-pair.toml"));
    assert_eq!(with(&d, &["maker"]), amount(0, 0));
    assert_eq!(with(&d, &["approver"]), amount(0, 0));
    assert_eq!(with(&d, &["maker", "approver"]), amount(10, 2));
}

#[test]
fn the_key_that_stops_also_starts() {
    let d = describe(include_str!("tiny/3-restart.toml"));
    for one in ["maker", "approver", "stopper"] {
        assert_eq!(with(&d, &[one]), amount(0, 0), "{one}");
    }
    assert_eq!(with(&d, &["maker", "approver"]), amount(10, 2));
    assert_eq!(with(&d, &["maker", "stopper"]), amount(0, 0));
    assert_eq!(with(&d, &["approver", "stopper"]), amount(0, 0));
    assert_eq!(with(&d, &["maker", "approver", "stopper"]), amount(60, 12));
}

#[test]
fn a_price_in_steps() {
    let d = describe(include_str!("tiny/4-price-steps.toml"));
    assert_eq!(with(&d, &["publisher"]), amount(0, 0));
    assert_eq!(with(&d, &["stopper"]), amount(0, 0));
    assert_eq!(with(&d, &["publisher", "stopper"]), amount(27, 5));
}

#[test]
fn an_admin_change_nobody_cancels_in_time() {
    let text = include_str!("tiny/5-admin.toml");
    let d = describe(text);
    assert_eq!(with(&d, &["boss"]), (Loss::NoLimit, 2));
    assert_eq!(with(&d, &["payout"]), amount(5, 1));
    assert_eq!(with(&d, &["boss", "payout"]), (Loss::NoLimit, 2));
    let slower = describe(&text.replace("waits_hours = 2", "waits_hours = 4"));
    assert_eq!(with(&slower, &["boss"]), amount(0, 0));
    assert_eq!(with(&slower, &["boss", "payout"]), amount(5, 1));
}

#[test]
fn an_emergency_price_that_grows_old() {
    let d = describe(include_str!("tiny/6-emergency.toml"));
    assert_eq!(with(&d, &["emergency"]), amount(90, 2));
    assert_eq!(with(&d, &["stopper"]), amount(0, 0));
    assert_eq!(with(&d, &["quoter"]), amount(10, 1));
    assert_eq!(with(&d, &["emergency", "stopper"]), amount(270, 7));
    assert_eq!(with(&d, &["emergency", "quoter"]), amount(136, 3));
    assert_eq!(with(&d, &["stopper", "quoter"]), amount(10, 1));
}
