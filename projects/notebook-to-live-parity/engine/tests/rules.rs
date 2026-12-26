use parity_engine::batch::{self, Mistakes, FINAL_TEXT, PUBLISHED, SPLIT_WORDS, WHOLE_SAMPLE};
use parity_engine::data::{self, format_time, parse_time, Data};
use parity_engine::desk::{self, Checks, Verdict};
use parity_engine::drill::{Plan, Restart};
use parity_engine::{answer, live, tokens, Settings};

const CLEAN: Mistakes = [false; 5];
const MODEL: &str = "token,weight\ngood,2\nbad,-2\nlisted,1\nde-listed,-1\n";

fn sample() -> Data {
    let read = |f: &str| std::fs::read_to_string(format!("{}/data/{f}.csv", env!("CARGO_MANIFEST_DIR"))).unwrap();
    data::load(&read("headlines"), &read("bars"), &read("model")).unwrap()
}

/// `n` bars of one symbol every 15 minutes from 2026-01-01T00:15Z, price 100 unless set.
fn bars(n: i64, set: &[(i64, f64)]) -> String {
    let t0 = parse_time("2026-01-01T00:00Z").unwrap();
    let mut out = String::from("time,symbol,close\n");
    for i in 1..=n {
        let close = set.iter().find(|s| s.0 == i).map_or(100.0, |s| s.1);
        out += &format!("{},AAA,{close}\n", format_time(t0 + i * 15));
    }
    out
}

/// Rows of (story, revision, published, received, text); times in minutes after the start.
fn news(rows: &[(&str, u32, i64, i64, &str)]) -> String {
    let t0 = parse_time("2026-01-01T00:00Z").unwrap();
    let mut out = String::from("story,revision,symbol,published_at,received_at,text\n");
    for (story, revision, p, r, text) in rows {
        out += &format!("{story},{revision},AAA,{},{},{text}\n", format_time(t0 + p), format_time(t0 + r));
    }
    out
}

fn mistake(c: usize) -> Mistakes {
    let mut m = CLEAN;
    m[c] = true;
    m
}

fn raw(d: &Data, m: &Mistakes, bar: usize) -> f64 {
    batch::decide(d, m, &Settings::default())[bar - 1].raw
}

#[test]
fn a_late_headline_counts_only_once_it_has_arrived() {
    // Published 13 minutes before bar 100 closes (minute 1500), received 4 minutes after it.
    let d = data::load(&news(&[("a", 0, 1487, 1504, "good")]), &bars(110, &[]), MODEL).unwrap();
    assert_eq!(raw(&d, &CLEAN, 100), 0.0);
    assert_eq!(raw(&d, &CLEAN, 101), 2.0);
    assert_eq!(raw(&d, &mistake(PUBLISHED), 100), 2.0);
    // 60 minutes later it is gone: bar 104 closes at 1560, bar 105 at 1575.
    assert_eq!(raw(&d, &CLEAN, 104), 2.0);
    assert_eq!(raw(&d, &CLEAN, 105), 0.0);
}

#[test]
fn an_edit_counts_only_from_the_minute_it_arrives() {
    let rows = [("a", 0, 1490, 1495, "good"), ("a", 1, 1510, 1515, "bad")];
    let d = data::load(&news(&rows), &bars(110, &[]), MODEL).unwrap();
    assert_eq!(raw(&d, &CLEAN, 100), 2.0);
    // The edit lands on the very minute bar 101 closes, and is already there.
    assert_eq!(raw(&d, &CLEAN, 101), -2.0);
    assert_eq!(raw(&d, &mistake(FINAL_TEXT), 100), -2.0);
}

#[test]
fn a_late_edit_does_not_bring_an_old_story_back() {
    let rows = [("a", 0, 1490, 1495, "good"), ("a", 1, 1600, 1601, "bad")];
    let d = data::load(&news(&rows), &bars(120, &[]), MODEL).unwrap();
    let out = live::run(&d, false, &Settings::default());
    assert!(out[106..].iter().all(|x| x.raw == 0.0));
}

#[test]
fn scaling_uses_only_the_past_and_waits_for_96_bars() {
    // Bar 96 holds the only story: mean 2/96, sample variance (2 - 2/96)^2/95 + 95*(2/96)^2/95 = 4/96.
    let d = data::load(&news(&[("a", 0, 1430, 1431, "good")]), &bars(200, &[]), MODEL).unwrap();
    let live = batch::decide(&d, &CLEAN, &Settings::default());
    assert!(live[..95].iter().all(|x| x.position == 0 && x.std == 0.0));
    assert!((live[95].mean - 2.0 / 96.0).abs() < 1e-12);
    assert!((live[95].std - (4.0f64 / 96.0).sqrt()).abs() < 1e-12);
    assert_eq!(live[95].position, 1);
    // Over all 200 bars the story fills four of them: mean 8/200.
    let whole = batch::decide(&d, &mistake(WHOLE_SAMPLE), &Settings::default());
    assert!((whole[0].mean - 0.04).abs() < 1e-12);
}

#[test]
fn money_is_made_on_the_next_bar_and_costs_are_paid_on_each_change() {
    let d = data::load(&news(&[("a", 0, 1, 2, "good")]), &bars(100, &[(3, 110.0)]), MODEL).unwrap();
    let mut p = vec![0i8; 100];
    p[1] = 1;
    let s = Settings::default();
    // Long after bar 2: earns 10 % of 100,000 on bar 3, less 5 basis points in; out at bar 3 costs 50 more.
    let live = batch::pnl(&d, &p, false, &s);
    assert!((live[1] - 9_950.0).abs() < 1e-6 && (live[2] + 50.0).abs() < 1e-6);
    // The notebook books bar 2 itself, which did not move.
    let same = batch::pnl(&d, &p, true, &s);
    assert!((same[1] + 50.0).abs() < 1e-6);
}

#[test]
fn the_first_port_turns_a_de_listing_into_a_listing() {
    assert_eq!(tokens::notebook("KELP De-listed, re-opened - a- -b 24h"), ["kelp", "de-listed", "re-opened", "a", "b", "24h"]);
    assert_eq!(tokens::first_port("De-listed"), ["de", "listed"]);
    let d = data::load(&news(&[("a", 0, 1490, 1495, "de-listed")]), &bars(110, &[]), MODEL).unwrap();
    assert_eq!(raw(&d, &CLEAN, 100), -1.0);
    assert_eq!(raw(&d, &mistake(SPLIT_WORDS), 100), 1.0);
}

#[test]
fn the_live_engine_and_the_corrected_history_agree_at_any_delay() {
    let d = sample();
    for delay in [0, 7, 60] {
        for split in [false, true] {
            let s = Settings { delay, ..Settings::default() };
            let mut m = CLEAN;
            m[SPLIT_WORDS] = split;
            assert_eq!(live::run(&d, split, &s), batch::decide(&d, &m, &s), "delay {delay}");
        }
    }
}

#[test]
fn shares_sum_to_the_gap_and_correcting_all_closes_it() {
    let (d, s) = (sample(), Settings::default());
    let r = desk::report(&d, &CLEAN, false, &s);
    let sum: f64 = r.causes.iter().map(|c| c.share).sum();
    assert!((sum - (r.notebook - r.port)).abs() < 1e-6);
    assert!(r.differ > 0 && r.verdict == Verdict::Differs);
    for c in &r.causes {
        assert!(!c.cases.is_empty());
    }
    let r = desk::report(&d, &[true; 5], true, &s);
    assert_eq!((r.differ, r.restarts_ok), (0, r.restarts));
    assert!((r.notebook - r.port).abs() < 1e-9 && (r.port - r.honest).abs() < 1e-9);
    assert_eq!(r.verdict, Verdict::ShadowRun);
    let r = desk::report(&d, &[true; 5], false, &s);
    assert_eq!(r.verdict, Verdict::LosesStateOnRestart);
}

#[test]
fn one_open_mistake_carries_the_whole_gap() {
    let (d, s) = (sample(), Settings::default());
    for c in 0..5 {
        let mut fixed = [true; 5];
        fixed[c] = false;
        let r = desk::report(&d, &fixed, true, &s);
        assert!((r.causes[c].share - (r.notebook - r.port)).abs() < 1e-6);
        assert_eq!(r.causes.iter().filter(|x| x.open).count(), 1);
        if c != batch::SAME_BAR {
            assert_eq!(r.causes[c].settles, r.differ);
        }
    }
}

#[test]
fn a_restart_from_a_snapshot_decides_as_if_nothing_had_happened() {
    let (d, s) = (sample(), Settings::default());
    let plan = Plan::new(&d, false, &s);
    let first = d.bars[0].time;
    for i in 0..40 {
        let crash = first + i * 15 * 33;
        for damaged in [false, true] {
            let r = plan.run(crash, 45, Restart::Snapshot { damaged });
            assert_eq!((r.wrong, r.unknown.len(), r.missed), (0, 0, 9), "crash {i}");
            assert_eq!(r.refused.is_some(), damaged && i > 0, "crash {i}");
        }
        assert!(plan.run(crash, 0, Restart::Snapshot { damaged: false }).cost.abs() < 1e-6);
    }
}

#[test]
fn an_empty_restart_forgets_what_it_holds() {
    let (d, s) = (sample(), Settings::default());
    let calm = live::run(&d, false, &s);
    let open = (600..d.bars.len()).find(|&i| calm[i].position != 0).unwrap();
    let r = Plan::new(&d, false, &s).run(d.bars[open].time, 15, Restart::Empty);
    assert!(r.unknown.contains(&(d.bars[open].symbol, calm[open].position)));
    assert!(r.wrong > 0);
}

#[test]
fn a_changed_snapshot_is_refused() {
    let saved = live::Engine::new(2).save();
    assert!(live::Engine::restore(&saved).is_ok());
    assert!(live::Engine::restore(&saved.replace("0,", "1,")).is_err());
    assert!(live::Engine::restore("12").is_err());
}

#[test]
fn the_verdict_names_the_first_thing_in_the_way() {
    let all = || Checks { same_decisions: true, same_money: true, restarts: true, pays: true, margin: true };
    assert_eq!(all().verdict(), Verdict::ShadowRun);
    assert_eq!(Checks { margin: false, ..all() }.verdict(), Verdict::TooFragile);
    assert_eq!(Checks { pays: false, margin: false, ..all() }.verdict(), Verdict::DoesNotPay);
    assert_eq!(Checks { restarts: false, pays: false, ..all() }.verdict(), Verdict::LosesStateOnRestart);
    assert_eq!(Checks { same_money: false, restarts: false, ..all() }.verdict(), Verdict::Differs);
}

#[test]
fn a_signal_that_does_not_cover_its_costs_is_stopped() {
    let s = Settings { cost_bps: 40.0, ..Settings::default() };
    let r = desk::report(&sample(), &[true; 5], true, &s);
    assert_eq!((r.verdict, r.delay_limit), (Verdict::DoesNotPay, None));
}

#[test]
fn the_signal_must_survive_the_delay_that_is_asked() {
    // On the sample it still pays 4 minutes later than today and loses at 5.
    let d = sample();
    for (margin, verdict) in [(4, Verdict::ShadowRun), (5, Verdict::TooFragile)] {
        let r = desk::report(&d, &[true; 5], true, &Settings { margin, ..Settings::default() });
        assert_eq!((r.verdict, r.delay_limit), (verdict, Some(4)));
    }
}

#[test]
fn bad_files_are_refused_with_the_line() {
    let b = bars(100, &[]);
    let ok = news(&[("a", 0, 5, 6, "good")]);
    let fails = |n: &str, b: &str, m: &str| data::load(n, b, m).unwrap_err();
    assert!(fails(&news(&[("a", 0, 5, 6, "good"), ("b", 0, 9, 8, "x")]), &b, MODEL).starts_with("Headlines, line 3: received before"));
    assert!(fails(&news(&[("a", 0, 5, 6, "good"), ("a", 0, 7, 8, "x")]), &b, MODEL).contains("line 3: this story already"));
    assert!(fails(&ok.replace("AAA", "BBB"), &b, MODEL).contains("no prices for symbol \"BBB\""));
    assert!(fails(&ok, &bars(96, &[]), MODEL).contains("AAA has 96 bars"));
    assert!(fails(&ok, &bars(100, &[(4, -1.0)]), MODEL).contains("Prices, line 5: close"));
    assert!(fails(&ok, "", MODEL).contains("Prices: the file is empty"));
    assert!(fails("a,b\n1,2", &b, MODEL).contains("needs a column named story"));
    assert!(fails(&ok, &b, "token,weight\nx,NaN").contains("Model, line 2"));
    assert!(fails(&ok.replace("good", "\"good"), &b, MODEL).contains("never closed"));
    assert!(data::load(&ok.replace("good", "\"good, \"\"bad\"\"\""), &b, MODEL).unwrap().headlines[0].text == "good, \"bad\"");
}

#[test]
fn times_are_read_strictly() {
    assert_eq!(parse_time("1970-01-02T00:01Z"), Some(1441));
    assert_eq!(format_time(parse_time("2028-02-29T23:59:00Z").unwrap()), "2028-02-29T23:59Z");
    for bad in ["2026-02-29T00:00Z", "2026-13-01T00:00Z", "2026-01-00T00:00Z", "2026-01-01T24:00Z", "2026-01-01", "2026-01-01T00:00:30Z", "é026-01-01T00:0", ""] {
        assert_eq!(parse_time(bad), None, "{bad}");
    }
}

#[test]
fn requests_that_make_no_sense_get_a_sentence_back() {
    assert!(answer("{").contains("Request not understood"));
    assert!(answer(r#"{"op":"expected","settings":{"threshold":1,"cost_bps":1,"notional":1,"delay":0,"margin":3}}"#).contains("No data loaded"));
}

#[test]
fn a_price_that_jumps_out_of_scale_is_refused() {
    let n = news(&[("a", 0, 1487, 1504, "good")]);
    let why = data::load(&n, &bars(100, &[(4, 1e300)]), MODEL).unwrap_err();
    assert!(why.contains("Prices, line 5") && why.contains("100 times"), "{why}");
    assert!(data::load(&n, &bars(100, &[(4, 0.5)]), MODEL).unwrap_err().contains("100 times"));
    assert!(data::load(&n, &bars(100, &[(4, 9_000.0)]), MODEL).is_ok());
}

#[test]
fn the_largest_files_it_accepts_are_answered_in_seconds() {
    let t0 = parse_time("2026-01-01T00:00Z").unwrap();
    let mut text = String::from("story,revision,symbol,published_at,received_at,text\n");
    for i in 0..data::MAX_HEADLINES as i64 {
        let t = t0 + i * 45;
        text += &format!("s{i},0,AAA,{},{},{}\n", format_time(t), format_time(t + 5), if i % 3 == 0 { "good" } else { "bad" });
    }
    let d = data::load(&text, &bars(data::MAX_BARS as i64, &[]), MODEL).unwrap();
    let start = std::time::Instant::now();
    desk::report(&d, &CLEAN, true, &Settings::default());
    let took = start.elapsed().as_secs_f64();
    println!("{took:.1} s");
    assert!(took < 20.0, "{took} s");
}

#[test]
fn the_expected_file_writes_no_minus_zero() {
    let text = desk::expected(&sample(), &Settings::default());
    assert_eq!(text.lines().nth(1), Some("2026-03-02T00:15Z,KELP,0.000000,0.000000,0"));
    assert!(!text.contains(",-0.000000"));
}
