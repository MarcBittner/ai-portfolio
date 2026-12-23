use goal_reward_delivery_lab::sim::{run, Backend, Faults, Report};

fn failed(report: &Report) -> Vec<&str> {
    report
        .checks
        .iter()
        .filter(|c| !c.passed)
        .map(|c| c.name)
        .collect()
}

fn coins(report: &Report) -> i64 {
    report.fans.iter().map(|f| f.coins).sum()
}

#[tokio::test(flavor = "multi_thread")]
async fn lost_reply_pays_twice_without_a_key() {
    let faults = Faults {
        lost_reply: true,
        ..Faults::default()
    };
    let before = run(Backend::Inherited, faults).await.unwrap();
    assert_eq!(coins(&before), 230);
    let after = run(Backend::Stabilized, faults).await.unwrap();
    assert_eq!(coins(&after), 200);
    assert!(failed(&after).is_empty(), "{:?}", after.checks);
}

#[tokio::test(flavor = "multi_thread")]
async fn crash_loses_rewards_without_an_outbox() {
    let faults = Faults {
        crash: true,
        ..Faults::default()
    };
    let before = run(Backend::Inherited, faults).await.unwrap();
    assert_eq!(coins(&before), 70);
    let after = run(Backend::Stabilized, faults).await.unwrap();
    assert!(failed(&after).is_empty(), "{:?}", after.checks);
    assert!(after.log.iter().any(|l| l.text.contains("already used")));
}

#[tokio::test(flavor = "multi_thread")]
async fn duplicate_goal_is_accepted_once() {
    let faults = Faults {
        duplicate_goal: true,
        ..Faults::default()
    };
    let before = run(Backend::Inherited, faults).await.unwrap();
    assert_eq!(coins(&before), 400);
    let after = run(Backend::Stabilized, faults).await.unwrap();
    assert!(failed(&after).is_empty(), "{:?}", after.checks);
}

#[tokio::test(flavor = "multi_thread")]
async fn slow_push_does_not_hold_back_chat() {
    let faults = Faults {
        slow_push: true,
        ..Faults::default()
    };
    let before = run(Backend::Inherited, faults).await.unwrap();
    assert_eq!(failed(&before), ["Feed and chat show the goal in time"]);
    let after = run(Backend::Stabilized, faults).await.unwrap();
    assert!(failed(&after).is_empty(), "{:?}", after.checks);
}

#[tokio::test(flavor = "multi_thread")]
async fn every_combination_of_faults_holds_after_stabilizing() {
    for bits in 0..16 {
        let faults = Faults {
            slow_push: bits & 1 != 0,
            lost_reply: bits & 2 != 0,
            crash: bits & 4 != 0,
            duplicate_goal: bits & 8 != 0,
        };
        let after = run(Backend::Stabilized, faults).await.unwrap();
        assert!(failed(&after).is_empty(), "{faults:?} {:?}", after.checks);
    }
}
