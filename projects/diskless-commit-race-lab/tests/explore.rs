use racelab::commit::Rules;
use racelab::explore::{Kind, MOST_STATES, Setup, cure, search, walk};

fn turn_on(mut r: Rules, name: &str) -> Rules {
    match name {
        "free_number" => r.free_number = true,
        "check_sequence" => r.check_sequence = true,
        "check_again" => r.check_again = true,
        _ => r.bar_first = true,
    }
    r
}

#[test]
fn each_rule_uncovers_the_next_race_until_no_order_breaks_a_promise() {
    let mut r = Rules {
        free_number: true,
        ..Rules::NONE
    };
    let mut story = vec![];
    let end = loop {
        let f = search(r, Setup::START, MOST_STATES);
        let Some(fault) = f.fault else { break f };
        let c = cure(r, Setup::START, &f.steps);
        story.push((fault.kind, f.steps.len(), c.clone()));
        r = turn_on(r, c[0]);
    };
    assert_eq!(
        story,
        [
            (Kind::Twice, 6, vec!["check_again"]),
            (Kind::Lost, 7, vec!["bar_first"]),
            (Kind::Twice, 8, vec!["check_sequence"])
        ]
    );
    assert_eq!((r, end.complete, end.states), (Rules::ALL, true, 44_661));
}

#[test]
fn with_all_rules_larger_traffic_holds_too() {
    let setups = [
        Setup {
            p: 2,
            q: 1,
            retries: 1,
            lost: 1,
            cleaner: true,
        },
        Setup {
            p: 3,
            q: 0,
            retries: 1,
            lost: 1,
            cleaner: true,
        },
        Setup {
            p: 2,
            q: 0,
            retries: 2,
            lost: 1,
            cleaner: true,
        },
    ];
    let all: Vec<_> = setups.into_iter().map(|s| std::thread::spawn(move || search(Rules::ALL, s, 700_000))).collect();
    for f in all.into_iter().map(|t| t.join().unwrap()) {
        assert!(f.fault.is_none() && f.complete, "{f:?}");
    }
}

#[test]
fn writing_over_a_taken_number_loses_an_acknowledged_batch() {
    let quiet = Setup {
        p: 1,
        q: 1,
        retries: 0,
        lost: 0,
        cleaner: false,
    };
    let f = search(
        Rules {
            free_number: false,
            ..Rules::ALL
        },
        quiet,
        MOST_STATES,
    );
    assert_eq!(f.fault.unwrap().kind, Kind::Lost);
    // Two sends, two uploads, two reads, one commit with its answer, and the commit that writes over it.
    assert_eq!(f.steps.len(), 9);
    assert!(search(Rules::ALL, quiet, MOST_STATES).fault.is_none());
}

#[test]
fn without_the_shared_sequence_a_batch_that_was_overtaken_is_lost_or_out_of_order() {
    let r = Rules {
        check_sequence: false,
        ..Rules::ALL
    };
    let two = Setup {
        p: 2,
        q: 0,
        retries: 1,
        lost: 0,
        cleaner: false,
    };
    // P2 overtakes P1 on engine A, which then takes P1 for an old repeat. The producer believes it.
    let lost = search(r, Setup { retries: 0, ..two }, MOST_STATES);
    assert_eq!(lost.fault.unwrap().kind, Kind::Lost);
    // The same start, but P1 goes to engine B, which has not seen the producer yet.
    let steps = [
        "send-0-0",
        "work-0",
        "send-0-1",
        "work-1",
        "work-1",
        "work-1",
        "resend-0-0",
        "work-2",
        "work-2",
        "work-2",
    ]
    .map(String::from);
    assert_eq!(walk(r, two, &steps).fault.unwrap().kind, Kind::OutOfOrder);
    assert!(search(Rules::ALL, two, MOST_STATES).fault.is_none());
}

#[test]
fn a_walk_replays_a_found_order_and_ignores_impossible_steps() {
    let r = Rules {
        free_number: true,
        ..Rules::NONE
    };
    let f = search(r, Setup::START, MOST_STATES);
    let w = walk(r, Setup::START, &f.steps);
    assert_eq!(w.fault, f.fault);
    assert_eq!((w.rows.len(), w.left_out), (6, 0));
    let w = walk(r, Setup::START, &["send-0-0".into(), "work-7".into(), "clean".into()]);
    assert_eq!((w.rows.len(), w.left_out), (1, 2));
}

#[test]
fn a_search_that_is_cut_off_says_so() {
    let f = search(Rules::ALL, Setup::START, 100);
    assert!(f.fault.is_none() && !f.complete);
}
