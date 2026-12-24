//! The search with its shortcuts against a plain search that has none and tries every smaller amount.
use lossmap_core::model::{Cap, Emergency, Loss, Power, Powers, PriceRule, Rules};
use lossmap_core::search::{search, search_in, Found, Mode};
use rand::{rngs::StdRng, Rng, SeedableRng};

/// Every price is a whole number of tokens for this amount, so rounding plays no part.
const GRAIN: u64 = 10_000;

/// With steps of 50 %: 6667 is the lowest price from which one step leads back to 10000, 4445 the lowest
/// from which one step leads to 6667, and so on.
const PRICES: [u16; 5] = [10_000, 8_000, 6_667, 4_445, 2_964];

fn random_rules(rng: &mut StdRng) -> Rules {
    let mut cap = |chance: f64| {
        rng.gen_bool(chance).then(|| Cap { amount: rng.gen_range(1..=3) * GRAIN, hours: rng.gen_range(1..=3) })
    };
    let (mint, redeem, swap, window) = (cap(0.6), cap(0.4), cap(0.4), cap(0.7));
    Rules {
        hours: rng.gen_range(2..=5),
        mint,
        redeem,
        swap: swap.map(|c| (c, 40)),
        window,
        price: PriceRule {
            step_percent: 50,
            every_hours: rng.gen_range(1..=2),
            waits_hours: rng.gen_range(0..=1),
            max_age_hours: rng.gen_range(1..=3),
        },
        emergency: rng.gen_bool(0.5).then(|| Emergency { signatures: rng.gen_range(1..=2), lowest: 1_000 }),
        admin_waits: rng.gen_bool(0.3).then(|| rng.gen_range(0..=4)),
        compare_minutes: rng.gen_bool(0.9).then(|| [15, 60, 90, 120, 180][rng.gen_range(0..5)]),
        cancelled_within: rng.gen_bool(0.8).then(|| rng.gen_range(0..=3)),
    }
}

#[test]
fn shortcuts_lose_nothing() {
    let mut rng = StdRng::seed_from_u64(107);
    let (mut compared, mut with_loss) = (0, 0);
    while compared < 1000 {
        let rules = random_rules(&mut rng);
        let powers = Powers::of(&Power::ALL.into_iter().filter(|_| rng.gen_bool(0.35)).collect::<Vec<_>>());
        let Ok(plain) = search_in(Mode::Plain { grain: GRAIN, prices: &PRICES }, &rules, powers, 25_000) else { continue };
        let fast = search(&rules, powers, 1_000_000).expect("a tiny search");
        // Next to "no limit" the plain search does not count moves: it keeps the richer way to a state.
        let moves = |f: &Found| if f.loss == Loss::NoLimit { 0 } else { f.moves.len() };
        assert_eq!((fast.loss, moves(&fast)), (plain.loss, moves(&plain)), "{rules:?} {powers:?}\nfast {:?}\nplain {:?}", fast.moves, plain.moves);
        compared += 1;
        with_loss += usize::from(plain.loss > Loss::ZERO);
    }
    println!("{compared} tiny systems compared, {with_loss} of them with a loss");
    assert!(with_loss > compared / 4);
}
