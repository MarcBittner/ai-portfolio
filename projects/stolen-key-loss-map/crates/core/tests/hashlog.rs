use lossmap_core::hashlog::{check, Line, Witness};

fn log() -> Vec<Line> {
    let mut lines: Vec<Line> = Vec::new();
    for i in 0..6 {
        let s = |t: &str| format!("{t} {i}");
        lines.push(Line::after(lines.last(), s("hour"), s("who"), s("key"), s("what"), "signed".into()));
    }
    lines
}

fn text(lines: &[Line]) -> String {
    lines.iter().map(|l| serde_json::to_string(l).unwrap() + "\n").collect()
}

fn witness(lines: &[Line], n: u64) -> Witness {
    Witness { n, hash: lines[n as usize - 1].hash.clone() }
}

#[test]
fn a_good_log_passes() {
    let l = log();
    assert_eq!(check(&text(&l), &[witness(&l, 3), witness(&l, 6)]), Ok(6));
}

#[test]
fn a_changed_a_removed_and_a_swapped_line_are_named() {
    let mut l = log();
    l[2].who = "somebody else".into();
    assert!(check(&text(&l), &[]).unwrap_err().starts_with("line 3 was changed"));

    let mut l = log();
    l.remove(2);
    assert!(check(&text(&l), &[]).unwrap_err().starts_with("line 3 is missing or moved"));

    let mut l = log();
    l.swap(2, 3);
    assert!(check(&text(&l), &[]).unwrap_err().starts_with("line 3 is missing or moved"));
}

#[test]
fn a_line_changed_with_its_own_hash_breaks_the_next() {
    let mut l = log();
    l[2].who = "somebody else".into();
    let before = l[1].hash.clone();
    l[2].rehash(&before);
    assert!(check(&text(&l), &[]).unwrap_err().starts_with("line 4 does not follow"));
}

#[test]
fn a_log_rewritten_to_the_end_is_found_only_with_the_hash_kept_elsewhere() {
    let mut l = log();
    let kept = witness(&l, 6);
    l[2].who = "somebody else".into();
    for i in 2..6 {
        let before = l[i - 1].hash.clone();
        l[i].rehash(&before);
    }
    assert_eq!(check(&text(&l), &[]), Ok(6), "the log alone cannot show this");
    assert!(check(&text(&l), std::slice::from_ref(&kept)).unwrap_err().contains("the log was rewritten"));
    l.pop();
    assert!(check(&text(&l), &[kept]).unwrap_err().contains("the log ends at line 5"));
}
