use racelab::commit::Rules;
use racelab::load::{BATCHES, PRODUCERS, RECORDS, run};

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn with_all_rules_real_engines_keep_every_promise() {
    let runs = (0..4u64).map(|seed| tokio::spawn(async move { run(Rules::ALL, seed).await.unwrap() }));
    for r in runs.collect::<Vec<_>>() {
        let r = r.await.unwrap();
        assert_eq!((r.lost, r.twice, r.out_of_order), (0, 0, 0), "{r:?}");
        assert_eq!(r.acknowledged + r.not_acknowledged, PRODUCERS * BATCHES * RECORDS);
        assert_eq!(r.read_back, PRODUCERS * BATCHES * RECORDS);
        assert!(
            r.resent_batches > 0 && r.lost_answers > 0 && r.cleaned > 0 && r.engines_killed == 2,
            "the faults did not happen: {r:?}"
        );
    }
}

/// Which of the promises were broken in one of six runs: lost, twice.
async fn broken(rules: Rules) -> (bool, bool) {
    let runs = (0..6u64).map(|seed| tokio::spawn(async move { run(rules, seed).await.unwrap() }));
    let mut out = (false, false);
    for r in runs.collect::<Vec<_>>() {
        let r = r.await.unwrap();
        out = (out.0 || r.lost > 0, out.1 || r.twice > 0);
    }
    out
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn without_a_rule_real_engines_break_the_promise_the_race_finder_names() {
    assert!(
        broken(Rules {
            check_again: false,
            ..Rules::ALL
        })
        .await
        .1,
        "twice, without checking again"
    );
    assert!(
        broken(Rules {
            check_sequence: false,
            ..Rules::ALL
        })
        .await
        .1,
        "twice, with the memory of one engine"
    );
    assert!(
        broken(Rules {
            free_number: false,
            ..Rules::ALL
        })
        .await
        .0,
        "lost, with commits written over"
    );
    assert!(
        broken(Rules {
            bar_first: false,
            ..Rules::ALL
        })
        .await
        .0,
        "lost, with uploads deleted under a slow engine"
    );
}
