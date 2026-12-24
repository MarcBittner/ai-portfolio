//! The model against the running services, in both directions, with a clock that the test moves.
use lossmap_core::model::{Loss, Power, Powers};
use lossmap_core::report::{Action, Design, Searcher};
use lossmap_core::sample;
use lossmap_lab::ledger::Fault;
use lossmap_lab::system::{measure, timed, Local, Measured};
use lossmap_lab::thief::{Thief, TimedStep};
use rand::rngs::StdRng;
use rand::{Rng, SeedableRng};
use std::sync::Arc;

const SEED: u64 = 107;
const RANDOM_ATTACKS: usize = 3000;

fn designs() -> Vec<(&'static str, Design)> {
    let mut out = vec![("deployed", sample::deployed().unwrap()), ("fixed", sample::fixed().unwrap())];
    for c in sample::CHANGES {
        out.push((c.id, Design::read(sample::DESCRIPTION, Some(c.plan)).unwrap()));
    }
    out
}

/// Every single thing and every pair a thief can steal.
fn thieves(design: &Design) -> Vec<Vec<String>> {
    let ids: Vec<String> = design.units.iter().map(|u| u.id.clone()).collect();
    let mut out: Vec<Vec<String>> = ids.iter().map(|i| vec![i.clone()]).collect();
    for (i, a) in ids.iter().enumerate() {
        out.extend(ids[i + 1..].iter().map(|b| vec![a.clone(), b.clone()]));
    }
    out
}

async fn replay(design: &Design, stolen: &[String], steps: &[TimedStep], fault: Option<Fault>, every_round: bool) -> Result<Measured, String> {
    let mut system = Local::start(design, fault).await?;
    system.every_round = every_round;
    let files = system.setup.files(design, stolen);
    let mut thief = Thief::new(&system.setup.url("ledger"), &system.setup.ledger.system, &files, system.http.clone())?;
    for step in steps {
        system.advance(step.hour * 60).await?;
        thief.act(step.hour * 60, &step.action, step.key.as_deref()).await.map_err(|e| format!("step {} at hour {}: {e}", step.n, step.hour))?;
    }
    Ok(measure(&system.book().await?))
}

/// Runs jobs twelve at a time: they mostly wait for each other's answers.
async fn all<T: Send + 'static, F: std::future::Future<Output = T> + Send + 'static>(jobs: Vec<F>) -> Vec<T> {
    let gate = Arc::new(tokio::sync::Semaphore::new(12));
    let running: Vec<_> = jobs
        .into_iter()
        .map(|job| {
            let gate = gate.clone();
            tokio::spawn(async move {
                let _turn = gate.acquire_owned().await;
                job.await
            })
        })
        .collect();
    let mut out = Vec::new();
    for r in running {
        out.push(r.await.unwrap());
    }
    out
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn every_attack_found_gives_the_same_loss_when_it_is_run() {
    let mut jobs = Vec::new();
    for (name, design) in designs() {
        let design = Arc::new(design);
        let mut s = Searcher::default();
        for stolen in thieves(&design) {
            let ids: Vec<&str> = stolen.iter().map(String::as_str).collect();
            let outcome = design.attack(&mut s, &ids).unwrap();
            if outcome.loss == Loss::ZERO {
                continue;
            }
            let design = design.clone();
            jobs.push(async move {
                let got = replay(&design, &stolen, &timed(&outcome), None, false).await;
                assert_eq!(got, Ok(Measured(outcome.loss)), "{name}, {stolen:?}");
            });
        }
    }
    let count = all(jobs).await.len();
    println!("{count} attacks found by the search were run: each gave the computed loss");
    assert!(count > 80);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn skipping_quiet_comparisons_changes_nothing() {
    let design = sample::deployed().unwrap();
    let stolen = vec!["operations".to_string()];
    let outcome = design.attack(&mut Searcher::default(), &["operations"]).unwrap();
    assert_eq!(replay(&design, &stolen, &timed(&outcome), None, true).await, Ok(Measured(outcome.loss)));
}

/// All services share this test's one thread, so blocking it delays every answer.
#[tokio::test]
async fn a_busy_machine_is_not_a_silent_custodian() {
    let mut system = Local::start(&sample::fixed().unwrap(), None).await.unwrap();
    let busy = tokio::spawn(async {
        for _ in 0..3 {
            std::thread::sleep(std::time::Duration::from_millis(600));
            tokio::task::yield_now().await;
        }
    });
    system.advance(60).await.unwrap();
    busy.await.unwrap();
    let book = system.book().await.unwrap();
    assert_eq!((book.paused, book.last_compared, book.last_matched), (None, 60, Some(true)));
}

/// One random attempt: useful and useless moves, any quarter of an hour, any amount, sometimes a changed
/// copy of the best attack.
fn random_attack(rng: &mut StdRng, design: &Design, stolen: &[String], best: &[TimedStep]) -> Vec<(u64, Action, Option<String>)> {
    let units: Vec<_> = design.units.iter().filter(|u| stolen.contains(&u.id)).collect();
    let powers = units.iter().fold(Powers::default(), |a, u| a.union(u.powers));
    let file = |p: Power| {
        let keys = design.units.iter().filter(|u| units.iter().any(|x| x.files.contains(&u.id)));
        keys.into_iter().find(|u| u.powers.has(p)).map(|u| u.id.clone())
    };
    let r = &design.description.rules;
    let mut out: Vec<(u64, Action, Option<String>)> = Vec::new();
    if rng.gen_bool(0.4) {
        for s in best {
            if rng.gen_bool(0.95) {
                out.push((s.hour * 60 + if rng.gen_bool(0.3) { 15 * rng.gen_range(0..8) } else { 0 }, s.action.clone(), s.key.clone()));
            }
        }
    }
    let amount = |rng: &mut StdRng, cap: u64| match rng.gen_range(0..4) {
        0 => rng.gen_range(1..=cap),
        1 => cap / 2,
        2 => cap + rng.gen_range(1..=cap),
        _ => cap,
    };
    let price = |rng: &mut StdRng| [100, 100, 90, 9000, 8100, 9500, 10_000, 11_000, 20_000][rng.gen_range(0..9)];
    let span = [8, 30, 72][rng.gen_range(0..3)] * 4;
    for _ in 0..rng.gen_range(3..25) {
        let at = rng.gen_range(0..span) * 15;
        let mut choices: Vec<(Action, Option<String>)> = vec![(Action::Window { amount: amount(rng, r.window.unwrap().amount) }, None)];
        for p in powers.iter() {
            let a = match p {
                Power::Mint => Action::Mint { amount: amount(rng, r.mint.unwrap().amount) },
                Power::Redeem => Action::Redeem { amount: amount(rng, r.redeem.unwrap().amount) },
                Power::Approve => Action::Approve,
                Power::Price => Action::Publish { price: price(rng) },
                Power::Emergency1 | Power::Emergency2 => continue,
                Power::Stop => Action::Stop,
                Power::Start => Action::Start,
                Power::Admin => [Action::Queue, Action::Execute][rng.gen_range(0..2)].clone(),
                Power::Swap => Action::Swap { amount: amount(rng, r.swap.unwrap().0.amount), price: [98, 9800, 9000, price(rng)][rng.gen_range(0..4)] },
                Power::Compare => Action::FalseMatch,
            };
            choices.push((a, file(p)));
        }
        if powers.has(Power::Emergency1) && powers.has(Power::Emergency2) && rng.gen_bool(0.3) {
            let price = price(rng);
            out.push((at, Action::SignPrice { price, signer: 1 }, file(Power::Emergency1)));
            out.push((at, Action::SignPrice { price, signer: 2 }, file(Power::Emergency2)));
            out.push((at, Action::SendPrice { price }, None));
        }
        let (action, key) = choices.swap_remove(rng.gen_range(0..choices.len()));
        out.push((at, action, key));
    }
    out.retain(|x| x.0 < u64::from(r.hours) * 60);
    out.sort_by_key(|x| x.0);
    out
}

/// Runs random attacks. Returns how many gained something, how many reached the computed loss, how many beat it.
async fn random_attacks(count: usize, seed: u64, fault: Option<Fault>) -> (usize, usize, usize) {
    let mut rng = StdRng::seed_from_u64(seed);
    let designs: Vec<Arc<Design>> = designs().into_iter().map(|d| Arc::new(d.1)).collect();
    let mut searchers: Vec<Searcher> = designs.iter().map(|_| Searcher::default()).collect();
    let mut jobs = Vec::new();
    for _ in 0..count {
        let d = rng.gen_range(0..designs.len());
        let design = designs[d].clone();
        let all = thieves(&design);
        let stolen = all[rng.gen_range(0..all.len())].clone();
        let ids: Vec<&str> = stolen.iter().map(String::as_str).collect();
        let outcome = design.attack(&mut searchers[d], &ids).unwrap();
        let attack = random_attack(&mut rng, &design, &stolen, &timed(&outcome));
        jobs.push(async move {
            let mut system = Local::start(&design, fault).await.unwrap();
            let files = system.setup.files(&design, &stolen);
            let mut thief = Thief::new(&system.setup.url("ledger"), &system.setup.ledger.system, &files, system.http.clone()).unwrap();
            for (minute, action, key) in &attack {
                system.advance(*minute).await.unwrap();
                // A refusal does not stop this thief; the next move is tried anyway.
                let _ = thief.act(*minute, action, key.as_deref()).await;
            }
            let got = measure(&system.book().await.unwrap()).0;
            (got, outcome.loss, stolen, attack)
        });
    }
    let (mut gained, mut reached, mut beat) = (0, 0, 0);
    for (got, computed, stolen, attack) in all(jobs).await {
        gained += usize::from(got > Loss::ZERO);
        reached += usize::from(got == computed && got > Loss::ZERO);
        if got > computed {
            beat += 1;
            if fault.is_none() {
                println!("{stolen:?} got {got}, computed {computed}: {attack:?}");
            }
        }
    }
    (gained, reached, beat)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn random_attacks_never_beat_the_search() {
    let (gained, reached, beat) = random_attacks(RANDOM_ATTACKS, SEED, None).await;
    println!("seed {SEED}: {RANDOM_ATTACKS} random attacks run, {gained} gained something, {reached} reached the computed loss, {beat} did better");
    assert_eq!(beat, 0, "the model is wrong");
    assert!(gained > RANDOM_ATTACKS / 10 && reached > 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_broken_ledger_is_noticed_in_both_directions() {
    let design = sample::deployed().unwrap();
    let outcome = design.attack(&mut Searcher::default(), &["operations"]).unwrap();
    let got = replay(&design, &["operations".to_string()], &timed(&outcome), Some(Fault::CreditsLess), false).await.unwrap();
    assert_ne!(got, Measured(outcome.loss), "the measured loss must come from the ledger");
    let (_, _, beat) = random_attacks(300, SEED, Some(Fault::ForgetsCaps)).await;
    println!("a ledger that forgets its caps: {beat} of 300 random attacks beat the search");
    assert!(beat > 0);
}
