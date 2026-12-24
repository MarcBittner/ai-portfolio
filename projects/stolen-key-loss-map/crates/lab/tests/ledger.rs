//! The ledger refuses by itself, whatever the page shows.
use lossmap_core::report::Action;
use lossmap_core::sample;
use lossmap_lab::system::Local;
use lossmap_lab::thief::Thief;
use lossmap_lab::watcher::post;
use lossmap_lab::wire::{new_id, read_key, sign, Body, Order, RoleSignature, Signed};

struct Bench {
    system: Local,
}

impl Bench {
    async fn new() -> Bench {
        Bench { system: Local::start(&sample::fixed().unwrap(), None).await.unwrap() }
    }

    fn signed(&self, key: &str, role: &str, minute: u64, order: Order) -> Signed {
        let key = read_key(&self.system.setup.folder.join("signer").join(format!("{key}.key"))).unwrap();
        let body = serde_json::to_string(&Body { system: self.system.setup.ledger.system.clone(), id: new_id(), minute, order }).unwrap();
        let signature = sign(&key, &body);
        Signed { body, signatures: vec![RoleSignature { role: role.into(), signature }] }
    }

    async fn send(&self, signed: &Signed) -> Result<serde_json::Value, String> {
        post(&self.system.http, &format!("{}/act", self.system.setup.url("ledger")), signed).await
    }
}

fn mint(amount: u64) -> Order {
    Order::Mint { to: "customer-1".into(), amount }
}

#[tokio::test]
async fn a_request_counts_once() {
    let b = Bench::new().await;
    let order = b.signed("mint", "mint", 0, mint(5));
    assert!(b.send(&order).await.is_ok());
    assert_eq!(b.send(&order).await.unwrap_err(), "refused: this request was already used");
}

#[tokio::test]
async fn a_changed_amount_breaks_the_signature() {
    let b = Bench::new().await;
    let mut order = b.signed("mint", "mint", 0, mint(5));
    order.body = order.body.replace("\"amount\":5", "\"amount\":500");
    assert!(order.body.contains("500"));
    assert_eq!(b.send(&order).await.unwrap_err(), "refused: the signature is not by the key that holds the role \"mint\"");
}

#[tokio::test]
async fn the_wrong_role_is_refused() {
    let b = Bench::new().await;
    let with_other_key = b.signed("redeem", "mint", 0, mint(5));
    assert!(b.send(&with_other_key).await.unwrap_err().contains("not by the key that holds the role \"mint\""));
    let named_other_role = b.signed("redeem", "redeem", 0, mint(5));
    assert!(b.send(&named_other_role).await.unwrap_err().contains("signature for the role \"mint\" is missing"));
}

#[tokio::test]
async fn an_old_time_and_another_system_are_refused() {
    let mut b = Bench::new().await;
    let early = b.signed("mint", "mint", 0, mint(5));
    b.system.advance(120).await.unwrap();
    assert!(b.send(&early).await.unwrap_err().contains("60 minutes apart is the most"));
    let mut other = b.signed("mint", "mint", 120, mint(5));
    other.body = other.body.replace(&b.system.setup.ledger.system, "another-system");
    assert_eq!(b.send(&other).await.unwrap_err(), "refused: signed for another system");
}

#[tokio::test]
async fn one_key_cannot_give_both_signatures_after_the_fix() {
    let b = Bench::new().await;
    let files = b.system.setup.files(&sample::fixed().unwrap(), &["operations".to_string()]);
    let mut thief = Thief::new(&b.system.setup.url("ledger"), &b.system.setup.ledger.system, &files, b.system.http.clone()).unwrap();
    thief.act(0, &Action::SignPrice { price: 100, signer: 1 }, Some("operations")).await.unwrap();
    thief.act(0, &Action::SignPrice { price: 100, signer: 2 }, Some("operations")).await.unwrap();
    let answer = thief.act(0, &Action::SendPrice { price: 100 }, None).await.unwrap_err();
    assert_eq!(answer, "refused: the signature is not by the key that holds the role \"emergency-price-2\"");
}

#[tokio::test]
async fn a_ledger_started_by_hand_still_says_that_the_last_comparison_failed() {
    let b = Bench::new().await;
    let compared = |matches: bool| Order::Compared { matches, says: "test".into() };
    b.send(&b.signed("watcher", "compare", 0, compared(false))).await.unwrap();
    assert!(b.system.book().await.unwrap().paused.is_some());
    b.send(&b.signed("operations", "start", 0, Order::Start)).await.unwrap();
    let book = b.system.book().await.unwrap();
    assert_eq!((book.paused, book.last_matched), (None, Some(false)));
    b.send(&b.signed("watcher", "compare", 0, compared(true))).await.unwrap();
    assert_eq!(b.system.book().await.unwrap().last_matched, Some(true));
}

#[tokio::test]
async fn garbage_gets_an_answer_not_a_crash() {
    let b = Bench::new().await;
    for body in ["", "{}", "[1,2]", "{\"do\":\"mint\"}", "\u{0}"] {
        let signed = Signed { body: body.into(), signatures: vec![RoleSignature { role: "mint".into(), signature: "zz".into() }] };
        assert!(b.send(&signed).await.unwrap_err().starts_with("refused"));
    }
    assert!(b.system.book().await.is_ok());
}
