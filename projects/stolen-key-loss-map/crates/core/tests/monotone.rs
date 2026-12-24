//! More power never lowers the loss.
use lossmap_core::model::{Cap, Emergency, Power, Powers, PriceRule, Rules};
use lossmap_core::search::search;
use rand::{rngs::StdRng, Rng, SeedableRng};

fn rules(rng: &mut StdRng) -> Rules {
    let mut cap = || Cap { amount: rng.gen_range(1..=40) * 10_000, hours: rng.gen_range(1..=12) };
    let (mint, redeem, swap, window) = (cap(), cap(), cap(), cap());
    Rules {
        hours: rng.gen_range(6..=24),
        mint: Some(mint),
        redeem: Some(redeem),
        swap: Some((swap, rng.gen_range(0..=10))),
        window: Some(window),
        price: PriceRule { step_percent: 10, every_hours: rng.gen_range(1..=4), waits_hours: rng.gen_range(0..=3), max_age_hours: rng.gen_range(2..=12) },
        emergency: Some(Emergency { signatures: 2, lowest: rng.gen_range(1..=50) * 100 }),
        admin_waits: Some(rng.gen_range(1..=20)),
        compare_minutes: Some([15, 30, 60, 120, 360][rng.gen_range(0..5)]),
        cancelled_within: Some(rng.gen_range(1..=10)),
    }
}

#[test]
fn more_power_never_lowers_the_loss() {
    let mut rng = StdRng::seed_from_u64(5);
    let (mut asked, mut rose) = (0, 0);
    while asked < 1500 {
        let base = rules(&mut rng);
        let powers = Powers::of(&Power::ALL.into_iter().filter(|_| rng.gen_bool(0.3)).collect::<Vec<_>>());
        let (mut worse, mut more) = (base.clone(), powers);
        let double = |c: &mut Option<Cap>| {
            if let Some(c) = c {
                c.amount *= 2;
            }
        };
        let what = rng.gen_range(0..8);
        match what {
            0 | 1 => more = powers.with(Power::ALL[rng.gen_range(0..Power::ALL.len())]),
            2 => double(&mut worse.mint),
            3 => double(&mut worse.redeem),
            4 => double(&mut worse.window),
            // Slower only when every old comparison time that stays is still there: a multiple.
            5 => worse.compare_minutes = base.compare_minutes.map(|c| c * [2, 3, 10][rng.gen_range(0..3)]),
            6 => worse.cancelled_within = base.cancelled_within.map(|c| c + rng.gen_range(1..=12)),
            _ => worse.admin_waits = base.admin_waits.map(|w| w / 2),
        }
        let (Ok(a), Ok(b)) = (search(&base, powers, 60_000), search(&worse, more, 60_000)) else { continue };
        assert!(b.loss >= a.loss, "case {what}: {} became {}\n{base:?}\n{worse:?}\n{powers:?} {more:?}", a.loss, b.loss);
        asked += 1;
        rose += usize::from(b.loss > a.loss);
    }
    println!("{asked} comparisons, the loss rose in {rose}");
    assert!(rose > 100);
}
