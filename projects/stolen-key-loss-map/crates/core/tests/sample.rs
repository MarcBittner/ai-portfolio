//! The invented system: one key is enough as deployed, two are needed after the fix, and the five changes.
use lossmap_core::check::{check, Verdict};
use lossmap_core::model::Loss;
use lossmap_core::report::{Action, Design, Searcher};
use lossmap_core::sample;

#[test]
fn one_key_is_enough_as_deployed() {
    let report = sample::deployed().unwrap().report(3).unwrap();
    println!("{} states, {} searches", report.states, report.searches);
    assert_eq!(report.sentence, "The design says a thief needs two keys. As deployed, one is enough: the operations key.");
    assert_eq!(report.needs, Some(1));
    let row = report.rows.iter().find(|r| r.unit.id == "operations").unwrap();
    assert_eq!(row.unit.names, ["operations", "second_signature"]);
    assert_eq!(row.outcome.loss, Loss::Amount(3 * 495_000));
    let who: Vec<_> = row.unit.signers.iter().map(|s| s.name.as_str()).collect();
    assert_eq!(who, ["ci-agents", "operations-on-duty"]);
    let steps: Vec<_> = row.outcome.steps.iter().filter(|s| s.by_thief).map(|s| (s.hour, s.action.clone().unwrap())).collect();
    let (one, two, send) = (Action::SignPrice { price: 100, signer: 1 }, Action::SignPrice { price: 100, signer: 2 }, Action::SendPrice { price: 100 });
    let buy = Action::Window { amount: 500_000 };
    let expected = [
        (0, one.clone()), (0, two.clone()), (0, send.clone()), (0, buy.clone()),
        (24, Action::Start), (24, buy.clone()),
        // At 25:00 the price is too old. Of equal attacks the earliest is told, so it is renewed right then.
        (25, one), (25, two), (25, send),
        (48, Action::Start), (48, buy),
    ];
    let sorted = |v: &[(u16, Action)]| { let mut v: Vec<_> = v.iter().map(|x| format!("{:02} {:?}", x.0, x.1)).collect(); v.sort(); v };
    assert_eq!(sorted(&steps), sorted(&expected));
    assert_eq!(steps[2], (0, Action::SendPrice { price: 100 }), "the third step sends the price");
}

#[test]
fn two_keys_are_needed_after_the_fix() {
    let report = sample::fixed().unwrap().report(3).unwrap();
    println!("{} states, {} searches", report.states, report.searches);
    assert_eq!(report.needs, Some(2));
    let loss = |id: &str| report.rows.iter().find(|r| r.unit.id == id).unwrap().outcome.loss;
    assert_eq!(loss("operations"), Loss::ZERO);
    assert_eq!(loss("mint"), Loss::ZERO);
    assert_eq!(loss("redeem"), Loss::Amount(900_000));
    assert_eq!(loss("swap"), Loss::Amount(30_000));
    assert_eq!(loss("admin"), Loss::ZERO);
    let pair = |a: &str, b: &str| report.pairs.iter().find(|p| p.a == a && p.b == b).unwrap().outcome.clone();
    assert_eq!(pair("mint", "allowlist").loss, Loss::Amount(2_000_000));
    assert_eq!(pair("mint", "allowlist").ends, "The comparison stops it after 15 min.");
    assert_eq!(pair("operations", "second_signature").loss, Loss::Amount(3 * 495_000));
    for set in &report.smallest_sets {
        assert!(set.len() >= 2);
        for other in &report.smallest_sets {
            assert!(set == other || !other.iter().all(|k| set.contains(k)), "{set:?} contains {other:?}");
        }
    }
    println!("{:?}", report.smallest_sets);
}

#[test]
fn the_five_changes_end_as_they_should() {
    let base = sample::fixed().unwrap();
    let mut seen = Vec::new();
    for change in sample::CHANGES {
        let head = Design::read(sample::DESCRIPTION, Some(change.plan)).unwrap();
        let d = check(&base, &head, false).unwrap();
        println!("{}: {:?} {} states {:?}", change.id, d.verdict, d.states, d.reasons);
        assert_eq!(d.attack.is_some(), d.verdict != Verdict::Pass);
        seen.push((d.exit_code, d.needs_before, d.needs_after));
        if change.id == "4-higher-daily-cap" {
            assert_eq!((d.one_key_costs[0].before, d.one_key_costs[0].after), (Loss::Amount(900_000), Loss::Amount(1_350_000)));
        }
        if change.id == "3-short-wait-for-tests" {
            assert_eq!(d.attack.unwrap().outcome.loss, Loss::NoLimit);
        }
    }
    assert_eq!(seen, [(2, Some(2), Some(1)), (2, Some(2), Some(1)), (2, Some(2), Some(1)), (1, Some(2), Some(2)), (0, Some(2), Some(2))]);
}

#[test]
fn a_change_in_force_is_not_cancelled_afterwards() {
    let short = sample::DESCRIPTION.replace("waits_hours = 48", "waits_hours = 12");
    let design = Design::read(&short, None).unwrap();
    let outcome = design.attack(&mut Searcher::default(), &["admin"]).unwrap();
    assert_eq!(outcome.loss, Loss::NoLimit);
    let texts: Vec<&str> = outcome.steps.iter().map(|s| s.text.as_str()).collect();
    assert!(texts.iter().all(|t| !t.contains("cancels")), "{texts:?}");
}

#[test]
fn without_a_plan_nothing_is_called_deployed() {
    let sentence = Design::read(sample::DESCRIPTION, None).unwrap().report(2).unwrap().sentence;
    assert_eq!(sentence, "The design says a thief needs two keys. As described, that is true: no smaller set is enough.");
}

#[test]
fn a_changed_description_needs_a_person() {
    let base = sample::fixed().unwrap();
    assert_eq!(check(&base, &base, true).unwrap().verdict, Verdict::Person);
}
