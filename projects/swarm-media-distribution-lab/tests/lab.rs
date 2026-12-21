use swarmlab::api::{attacks, fetch_from_servers};
use swarmlab::content::*;
use swarmlab::dht::Dht;
use swarmlab::swarm::{run, Params, Strategy};

fn params() -> Params {
    Params { peers: 40, seeds: 2, mirrors: 2, churn: 0.1, corrupt: 0.0, seeds_leave: 0, mirrors_down: 0, max_ticks: 150, seed: 11 }
}

fn media() -> (Manifest, Vec<u8>) {
    let d = make_media(7, 128 * 1024);
    (publish("t.webm", &d, 4096, &signing_key(1)), d)
}

#[test]
fn honest_manifest_verifies_and_tampering_is_refused() {
    let (m, d) = media();
    assert!(verify_manifest(&m).is_ok());
    assert!(verify_piece(&m, 0, &d[..4096]));
    let rs = attacks();
    assert_eq!(rs[0]["accepted"], true);
    for r in &rs[1..] {
        assert_eq!(r["accepted"], false, "{r}");
    }
}

#[test]
fn dht_lookup_finds_announced_peers_despite_offline_nodes() {
    let (m, _) = media();
    let mut d = Dht::new(120, 3);
    for i in 0..10 {
        d.announce(i, i, &m.root);
    }
    d.set_offline(0.2, 3);
    let from = (10..120).find(|&i| d.nodes[i].online).unwrap();
    let (peers, l) = d.get_peers(from, &m.root);
    assert!(!peers.is_empty());
    assert!(l.rounds >= 1);
}

#[test]
fn everyone_finishes_and_corrupt_peers_are_rejected_by_hash() {
    let (m, d) = media();
    let mut p = params();
    p.corrupt = 0.2;
    let r = run(&m, &d, &p, Strategy::Rarest);
    assert_eq!(r.completed, r.leechers);
    assert!(r.rejected > 0);
}

#[test]
fn rarest_first_keeps_the_rarest_piece_alive_when_seeds_leave() {
    let (m, d) = media();
    let mut p = params();
    p.seeds_leave = 8;
    p.mirrors = 0;
    p.churn = 0.15;
    let rare = run(&m, &d, &p, Strategy::Rarest);
    let seq = run(&m, &d, &p, Strategy::Sequential);
    assert!(rare.completed >= seq.completed, "{} vs {}", rare.completed, seq.completed);
}

#[test]
fn media_survives_two_of_three_servers_and_a_lying_one() {
    assert_eq!(fetch_from_servers(&[0, 1], None)["complete"], true);
    assert_eq!(fetch_from_servers(&[2], Some(0))["complete"], true);
    assert_eq!(fetch_from_servers(&[0, 1, 2], None)["complete"], false);
}
