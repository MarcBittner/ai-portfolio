use crate::content::{magnet, make_media, publish, signing_key, verify_manifest, verify_piece, Manifest};
use crate::dht::Dht;
use crate::swarm::{run, Params, Strategy};
use axum::{extract::Query, response::Html, routing::get, Json, Router};
use serde::Deserialize;
use serde_json::{json, Value};

const MEDIA_SEED: u64 = 7;
const NAME: &str = "field-recording.webm";

fn sample(size_kib: usize, piece_kib: usize) -> (Manifest, Vec<u8>) {
    let size_kib = size_kib.clamp(64, 1024);
    let piece_kib = piece_kib.clamp(2, 64);
    let data = make_media(MEDIA_SEED, size_kib * 1024);
    let m = publish(NAME, &data, piece_kib * 1024, &signing_key(1));
    (m, data)
}

fn manifest_json(m: &Manifest) -> Value {
    json!({
        "name": m.name,
        "size_bytes": m.size,
        "piece_bytes": m.piece_len,
        "pieces": m.piece_hashes.len(),
        "root_sha256": hex::encode(m.root),
        "author_ed25519": hex::encode(m.author),
        "signature": hex::encode(m.sig),
        "magnet": magnet(m),
        "first_piece_hashes": m.piece_hashes.iter().take(4).map(hex::encode).collect::<Vec<_>>(),
    })
}

#[derive(Deserialize)]
pub struct ManifestQ {
    size_kib: Option<usize>,
    piece_kib: Option<usize>,
}

async fn manifest(Query(q): Query<ManifestQ>) -> Json<Value> {
    let (m, _) = sample(q.size_kib.unwrap_or(256), q.piece_kib.unwrap_or(4));
    let verdict = verify_manifest(&m);
    Json(json!({"manifest": manifest_json(&m), "verifies": verdict.is_ok()}))
}

pub fn attacks() -> Vec<Value> {
    let (m, data) = sample(256, 4);
    let mut out = vec![];
    let mut push = |name: &str, what: &str, accepted: bool, reason: String| {
        out.push(json!({"attack": name, "what": what, "accepted": accepted, "reason": reason}));
    };
    push("honest copy", "untouched manifest and piece 7", verify_manifest(&m).is_ok() && verify_piece(&m, 7, &data[7 * m.piece_len..8 * m.piece_len]), "all hashes and the signature match".into());
    let mut bad = data[7 * m.piece_len..8 * m.piece_len].to_vec();
    bad[100] ^= 1;
    let ok = verify_piece(&m, 7, &bad);
    push("one flipped bit in a piece", "a peer serves piece 7 with a single bit changed", ok, "piece hash differs from the signed list".into());
    let mut m2 = m.clone();
    m2.piece_hashes[3] = crate::content::sha(b"other");
    let r = verify_manifest(&m2);
    push("swapped piece hash", "a mirror lists a different hash for piece 3", r.is_ok(), r.err().unwrap_or_default());
    let mut m3 = m.clone();
    m3.name = "renamed.webm".into();
    let r = verify_manifest(&m3);
    push("renamed file", "a mirror republishes under another name, same signature", r.is_ok(), r.err().unwrap_or_default());
    let mut m4 = m.clone();
    m4.sig[10] ^= 1;
    let r = verify_manifest(&m4);
    push("damaged signature", "one signature byte changed", r.is_ok(), r.err().unwrap_or_default());
    let mut m5 = m.clone();
    m5.author = signing_key(2).verifying_key().to_bytes();
    let r = verify_manifest(&m5);
    push("someone else's key", "the author key swapped for another, signature kept", r.is_ok(), r.err().unwrap_or_default());
    out
}

async fn attack() -> Json<Value> {
    Json(json!({"results": attacks()}))
}

#[derive(Deserialize)]
pub struct DhtQ {
    nodes: Option<usize>,
    offline_pct: Option<usize>,
    seed: Option<u64>,
}

async fn dht(Query(q): Query<DhtQ>) -> Json<Value> {
    let n = q.nodes.unwrap_or(150).clamp(40, 500);
    let off = q.offline_pct.unwrap_or(20).min(80) as f64 / 100.0;
    let seed = q.seed.unwrap_or(5);
    let (m, _) = sample(256, 4);
    let mut d = Dht::new(n, seed);
    let mut announced = 0;
    for i in 0..12 {
        d.announce(i, i, &m.root);
        announced += 1;
    }
    d.set_offline(off, seed);
    let from = (0..n).find(|&i| d.nodes[i].online && i >= 12).unwrap_or(n - 1);
    let (peers, l) = d.get_peers(from, &m.root);
    let live = peers.iter().filter(|&&p| d.nodes[p].online).count();
    Json(json!({
        "nodes": n,
        "offline_pct": (off * 100.0) as usize,
        "announced_peers": announced,
        "infohash": hex::encode(m.root),
        "lookup_rounds": l.rounds,
        "nodes_queried": l.queried,
        "timeouts_from_offline_nodes": l.timeouts,
        "closest_nodes": l.closest.iter().map(|&j| json!({"node": j, "id": hex::encode(&d.nodes[j].id[..6]), "online": d.nodes[j].online})).collect::<Vec<_>>(),
        "peers_returned": peers,
        "peers_returned_online": live,
    }))
}

#[derive(Deserialize)]
pub struct SwarmQ {
    peers: Option<usize>,
    seeds: Option<usize>,
    churn_pct: Option<usize>,
    corrupt_pct: Option<usize>,
    seeds_leave: Option<usize>,
    mirrors_down: Option<usize>,
    mirrors: Option<usize>,
    seed: Option<u64>,
}

async fn swarm(Query(q): Query<SwarmQ>) -> Json<Value> {
    let p = Params {
        peers: q.peers.unwrap_or(60).clamp(5, 120),
        seeds: q.seeds.unwrap_or(2).clamp(0, 6),
        mirrors: q.mirrors.unwrap_or(2).min(4),
        churn: q.churn_pct.unwrap_or(10).min(60) as f64 / 100.0,
        corrupt: q.corrupt_pct.unwrap_or(0).min(50) as f64 / 100.0,
        seeds_leave: q.seeds_leave.unwrap_or(0).min(300),
        mirrors_down: q.mirrors_down.unwrap_or(0).min(300),
        max_ticks: 150,
        seed: q.seed.unwrap_or(11),
    };
    let (m, data) = sample(256, 4);
    let a = run(&m, &data, &p, Strategy::Rarest).to_json();
    let b = run(&m, &data, &p, Strategy::Sequential).to_json();
    Json(json!({"params": {"peers": p.peers, "seeds": p.seeds, "mirrors": p.mirrors, "churn_pct": (p.churn * 100.0) as usize, "corrupt_pct": (p.corrupt * 100.0) as usize, "seeds_leave_tick": p.seeds_leave, "mirrors_down_tick": p.mirrors_down, "pieces": m.piece_hashes.len()}, "rarest_first": a, "sequential": b}))
}

#[derive(Deserialize)]
pub struct ServersQ {
    down: Option<String>,
    bad: Option<usize>,
}

pub fn fetch_from_servers(down: &[usize], bad: Option<usize>) -> Value {
    let (m, data) = sample(256, 4);
    let n = m.piece_hashes.len();
    let mut served = [0usize; 3];
    let mut rejected = [0usize; 3];
    let mut got = 0;
    let mut failed = vec![];
    for k in 0..n {
        let mut ok = false;
        for off in 0..3 {
            let s = (k + off) % 3;
            if down.contains(&s) {
                continue;
            }
            let mut b = data[k * m.piece_len..(k + 1) * m.piece_len].to_vec();
            if bad == Some(s) {
                b[0] ^= 0x55;
            }
            if verify_piece(&m, k, &b) {
                served[s] += 1;
                got += 1;
                ok = true;
                break;
            }
            rejected[s] += 1;
        }
        if !ok {
            failed.push(k);
        }
    }
    json!({
        "pieces": n,
        "pieces_verified": got,
        "complete": got == n,
        "missing_pieces": failed,
        "per_server": (0..3).map(|s| json!({"server": format!("server-{}", s + 1), "down": down.contains(&s), "serving_corrupt_data": bad == Some(s), "pieces_served": served[s], "pieces_rejected": rejected[s]})).collect::<Vec<_>>(),
        "same_signed_root_every_time": hex::encode(m.root),
    })
}

async fn servers(Query(q): Query<ServersQ>) -> Json<Value> {
    let down: Vec<usize> = q.down.unwrap_or_default().split(',').filter_map(|x| x.trim().parse::<usize>().ok()).filter(|&x| (1..=3).contains(&x)).map(|x| x - 1).collect();
    Json(fetch_from_servers(&down, q.bad.filter(|b| (1..=3).contains(b)).map(|b| b - 1)))
}

async fn health() -> &'static str {
    "ok"
}

async fn index() -> Html<&'static str> {
    Html(include_str!("../static/index.html"))
}

pub fn router() -> Router {
    Router::new()
        .route("/", get(index))
        .route("/health", get(health))
        .route("/api/manifest", get(manifest))
        .route("/api/attack", get(attack))
        .route("/api/dht", get(dht))
        .route("/api/swarm", get(swarm))
        .route("/api/servers", get(servers))
}
