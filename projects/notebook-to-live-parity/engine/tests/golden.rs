//! The engine against two separate pandas programs, on the sample. The programs wrote tests/golden.

use parity_engine::{batch, data, live, Settings};

fn sample() -> data::Data {
    let read = |f: &str| std::fs::read_to_string(format!("{}/data/{f}.csv", env!("CARGO_MANIFEST_DIR"))).unwrap();
    data::load(&read("headlines"), &read("bars"), &read("model")).unwrap()
}

fn compare(file: &str, d: &data::Data, positions: Vec<i8>, pnl: Vec<f64>) {
    let text = std::fs::read_to_string(format!("{}/tests/golden/{file}.csv", env!("CARGO_MANIFEST_DIR"))).unwrap();
    let rows: Vec<Vec<&str>> = text.lines().skip(1).map(|l| l.split(',').collect()).collect();
    assert_eq!(rows.len(), d.bars.len());
    for (i, r) in rows.iter().enumerate() {
        assert_eq!(data::parse_time(r[0]).unwrap(), d.bars[i].time);
        assert_eq!(r[1], d.symbols[d.bars[i].symbol]);
        assert_eq!(r[2].parse::<i8>().unwrap(), positions[i], "{file} {} {}", r[0], r[1]);
        assert!((r[3].parse::<f64>().unwrap() - pnl[i]).abs() < 1e-5, "{file} {} {}: {} and {}", r[0], r[1], r[3], pnl[i]);
    }
}

#[test]
fn notebook_mode_repeats_the_notebook() {
    let (d, s) = (sample(), Settings::default());
    let p: Vec<i8> = batch::decide(&d, &[true, true, true, true, false], &s).iter().map(|x| x.position).collect();
    let money = batch::pnl(&d, &p, true, &s);
    compare("prototype", &d, p, money);
}

#[test]
fn the_live_engine_repeats_the_corrected_notebook() {
    let (d, s) = (sample(), Settings::default());
    let p: Vec<i8> = live::run(&d, false, &s).iter().map(|x| x.position).collect();
    let money = batch::pnl(&d, &p, false, &s);
    compare("corrected", &d, p, money);
}
