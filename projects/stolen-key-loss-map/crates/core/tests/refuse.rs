//! Impossible or huge descriptions are refused with a clear message, quickly.
use lossmap_core::report::Design;
use lossmap_core::sample::DESCRIPTION;
use std::time::{Duration, Instant};

fn refusal(text: &str) -> String {
    let start = Instant::now();
    let answer = Design::read(text, None).and_then(|d| d.report(2));
    // The limit is a number of states. The clock only catches a hang, because test machines are busy.
    assert!(start.elapsed() < Duration::from_secs(10), "took {:?}", start.elapsed());
    answer.err().unwrap_or_else(|| panic!("accepted:\n{text}"))
}

#[test]
fn circles_are_named() {
    let text = DESCRIPTION.replace(r#"holder = "treasury", "#, "").replace(
        "second_signature = {",
        "second_signature = { holder = \"x\", same_key_as = \"admin\",",
    );
    let text = text.replace("admin            = {", "admin            = { same_key_as = \"second_signature\",");
    let text = text.replace("holder = \"treasury\",           ", "");
    assert_eq!(refusal(&text), "the keys go round in a circle: second_signature -> admin -> second_signature");

    let logins = format!("{DESCRIPTION}\n[logins]\na = {{ becomes = [\"b\"] }}\nb = {{ becomes = [\"c\"] }}\nc = {{ becomes = [\"a\"] }}\n");
    assert_eq!(refusal(&logins), "the logins go round in a circle: a -> b -> c -> a");
}

#[test]
fn forty_keys_are_too_many() {
    let more: String = (0..40).map(|i| format!("k{i} = {{ holder = \"h\", may = [\"stop\"] }}\n")).collect();
    let text = DESCRIPTION.replace("[limits]", &format!("{more}\n[limits]"));
    assert!(refusal(&text).starts_with("49 keys; this tool searches at most 16"));
}

#[test]
fn too_many_states_are_refused_in_time() {
    // One key with every power, slow alarms and many price steps.
    let text = DESCRIPTION
        .replace(r#"may = ["mint"]"#, r#"may = ["mint", "approve", "price", "emergency-price-1", "emergency-price-2", "swap", "redeem", "start"]"#)
        .replace("every_minutes = 15", "every_minutes = 1000")
        .replace("cap = 2_000_000, hours = 24", "cap = 2_000_000, hours = 7")
        .replace("cap = 500_000, hours = 24", "cap = 500_000, hours = 11")
        .replace("step_percent = 10", "step_percent = 3");
    let message = refusal(&text);
    assert!(message.contains("states for one thief"), "{message}");
}

#[test]
fn mistakes_say_what_to_write() {
    let cases = [
        (DESCRIPTION.replace(r#"may = ["mint"]"#, r#"may = ["mnt"]"#), "\"mnt\" is not a power"),
        (DESCRIPTION.replace("mint            = { cap", "minted          = { cap"), "unknown field"),
        (DESCRIPTION.replace("hours = 72 ", "hours = 9000 "), "promise.hours is 9000"),
        (DESCRIPTION.replace("admin           = { waits_hours = 48 }", ""), "no limit for it"),
        ("x".repeat(200_000), "at most 102400 are read"),
        ("[promise]\nhours = 1\nkeys_needed = 1\n".to_string(), "no keys"),
        (format!("{DESCRIPTION}\n# 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"), "looks like a real key"),
    ];
    for (text, expected) in cases {
        let message = refusal(&text);
        assert!(message.contains(expected), "{message}");
    }
}

#[test]
fn a_description_without_a_plan_can_say_who_shares_a_key() {
    let text = DESCRIPTION.replace("second_signature = {", "second_signature = { same_key_as = \"operations\",");
    let report = Design::read(&text, None).unwrap().report(2).unwrap();
    assert_eq!(report.needs, Some(1));
    let text = format!("{DESCRIPTION}\n[logins]\ndeploy = {{ signs_with = [\"mint\"], becomes = [\"help\"] }}\nhelp = {{ signs_with = [\"allowlist\"] }}\n");
    let report = Design::read(&text, None).unwrap().report(2).unwrap();
    assert!(report.sentence.ends_with("one is enough: the deploy login."), "{}", report.sentence);
}
