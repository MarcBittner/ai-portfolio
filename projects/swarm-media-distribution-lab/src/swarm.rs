use crate::content::{verify_piece, Hash, Manifest};
use crate::dht::Dht;
use crate::rng::Rng;
use serde_json::{json, Value};

const PEER_SLOTS: usize = 2;
const MIRROR_SLOTS: usize = 6;
const DOWN_PER_TICK: usize = 2;
const DHT_NEIGHBORS: usize = 8;
const TRACKER_NEIGHBORS: usize = 3;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Strategy {
    Rarest,
    Sequential,
}

#[derive(Clone)]
pub struct Params {
    pub peers: usize,
    pub seeds: usize,
    pub mirrors: usize,
    pub churn: f64,
    pub corrupt: f64,
    pub seeds_leave: usize,
    pub mirrors_down: usize,
    pub max_ticks: usize,
    pub seed: u64,
}

struct Peer {
    have: Vec<bool>,
    count: usize,
    online: bool,
    seed: bool,
    evil: bool,
    banned: Vec<usize>,
    nbrs: Vec<usize>,
    slots: usize,
    done: Option<usize>,
}

pub struct Report {
    pub strategy: Strategy,
    pub leechers: usize,
    pub completed: usize,
    pub median_done: Option<usize>,
    pub p90_done: Option<usize>,
    pub rejected: usize,
    pub banned_links: usize,
    pub from_peers: usize,
    pub from_mirrors: usize,
    pub dht_found: usize,
    pub tracker_found: usize,
    pub avg_hops: f64,
    pub curve: Vec<f64>,
    pub min_avail: Vec<usize>,
}

fn pick(rng: &mut Rng, v: &[usize]) -> Option<usize> {
    if v.is_empty() {
        None
    } else {
        Some(v[rng.below(v.len())])
    }
}

pub fn run(m: &Manifest, media: &[u8], p: &Params, strat: Strategy) -> Report {
    let pieces = m.piece_hashes.len();
    let total = p.peers + p.seeds;
    let mut rng = Rng::new(p.seed);
    let mut dht = Dht::new(total.max(40), p.seed);
    let infohash: Hash = m.root;
    let mut peers: Vec<Peer> = (0..total)
        .map(|i| Peer {
            have: vec![i < p.seeds; pieces],
            count: if i < p.seeds { pieces } else { 0 },
            online: true,
            seed: i < p.seeds,
            evil: i >= p.seeds && rng.chance(p.corrupt),
            banned: vec![],
            nbrs: vec![],
            slots: 0,
            done: None,
        })
        .collect();
    let mut tracker: Vec<usize> = vec![];
    let (mut dht_found, mut tracker_found, mut hops, mut lookups) = (0usize, 0usize, 0usize, 0usize);
    for i in 0..total {
        if i >= p.seeds {
            let (found, l) = dht.get_peers(i, &infohash);
            hops += l.rounds;
            lookups += 1;
            let mut found = found;
            rng.shuffle(&mut found);
            for &j in found.iter().take(DHT_NEIGHBORS) {
                if !peers[i].nbrs.contains(&j) {
                    peers[i].nbrs.push(j);
                    peers[j].nbrs.push(i);
                    dht_found += 1;
                }
            }
            for _ in 0..TRACKER_NEIGHBORS {
                if let Some(j) = pick(&mut rng, &tracker) {
                    if !peers[i].nbrs.contains(&j) {
                        peers[i].nbrs.push(j);
                        peers[j].nbrs.push(i);
                        tracker_found += 1;
                    }
                }
            }
        }
        let l = dht.announce(i, i, &infohash);
        hops += l.rounds;
        lookups += 1;
        tracker.push(i);
    }

    let mut rejected = 0usize;
    let (mut from_peers, mut from_mirrors) = (0usize, 0usize);
    let mut curve = vec![];
    let mut min_avail = vec![];
    let leechers = p.peers;

    for t in 0..p.max_ticks {
        for q in peers.iter_mut() {
            if q.seed {
                if p.seeds_leave > 0 && t >= p.seeds_leave {
                    q.online = false;
                }
            } else if q.online && q.done.is_none() && rng.chance(p.churn) {
                q.online = false;
            } else if !q.online && rng.chance(0.3) {
                q.online = true;
            }
            q.slots = if q.online { PEER_SLOTS } else { 0 };
        }
        let mirror_online = p.mirrors > 0 && !(p.mirrors_down > 0 && t >= p.mirrors_down);
        let mut mirror_slots = if mirror_online { MIRROR_SLOTS * p.mirrors } else { 0 };

        let mut order: Vec<usize> = (p.seeds..total).filter(|&i| peers[i].online && peers[i].done.is_none()).collect();
        rng.shuffle(&mut order);
        for me in order {
            for _ in 0..DOWN_PER_TICK {
                let nbrs = peers[me].nbrs.clone();
                let mut avail = vec![0usize; pieces];
                for &j in &nbrs {
                    let q = &peers[j];
                    if q.online && !peers[me].banned.contains(&j) {
                        for k in 0..pieces {
                            if q.have[k] {
                                avail[k] += 1;
                            }
                        }
                    }
                }
                let wanted: Vec<usize> = (0..pieces)
                    .filter(|&k| !peers[me].have[k] && (avail[k] > 0 || mirror_slots > 0))
                    .collect();
                if wanted.is_empty() {
                    break;
                }
                let choice = match strat {
                    Strategy::Sequential => wanted[0],
                    Strategy::Rarest => {
                        let lo = wanted.iter().map(|&k| avail[k]).min().unwrap();
                        let tied: Vec<usize> = wanted.iter().copied().filter(|&k| avail[k] == lo).collect();
                        pick(&mut rng, &tied).unwrap()
                    }
                };
                let sources: Vec<usize> = nbrs
                    .iter()
                    .copied()
                    .filter(|&j| peers[j].online && peers[j].slots > 0 && peers[j].have[choice] && !peers[me].banned.contains(&j))
                    .collect();
                let (bytes, from): (Vec<u8>, Option<usize>) = if let Some(j) = pick(&mut rng, &sources) {
                    peers[j].slots -= 1;
                    let s = choice * m.piece_len;
                    let mut b = media[s..(s + m.piece_len).min(media.len())].to_vec();
                    if peers[j].evil {
                        b[0] ^= 0xFF;
                    }
                    (b, Some(j))
                } else if avail[choice] == 0 && mirror_slots > 0 {
                    mirror_slots -= 1;
                    let s = choice * m.piece_len;
                    (media[s..(s + m.piece_len).min(media.len())].to_vec(), None)
                } else {
                    continue;
                };
                if verify_piece(m, choice, &bytes) {
                    peers[me].have[choice] = true;
                    peers[me].count += 1;
                    if from.is_some() {
                        from_peers += 1;
                    } else {
                        from_mirrors += 1;
                    }
                } else {
                    rejected += 1;
                    if let Some(j) = from {
                        peers[me].banned.push(j);
                    }
                }
            }
            if peers[me].count == pieces && peers[me].done.is_none() {
                peers[me].done = Some(t + 1);
            }
        }

        let avg = peers[p.seeds..].iter().map(|q| q.count as f64 / pieces as f64).sum::<f64>() / leechers.max(1) as f64;
        curve.push((avg * 1000.0).round() / 10.0);
        let mut mn = usize::MAX;
        for k in 0..pieces {
            let c = peers.iter().filter(|q| q.online && q.have[k]).count();
            mn = mn.min(c);
        }
        min_avail.push(mn);
        if peers[p.seeds..].iter().all(|q| q.done.is_some()) {
            break;
        }
    }
    let mut done: Vec<usize> = peers[p.seeds..].iter().filter_map(|q| q.done).collect();
    done.sort();
    let at = |f: f64| if done.is_empty() { None } else { Some(done[((done.len() - 1) as f64 * f) as usize]) };
    Report {
        strategy: strat,
        leechers,
        completed: done.len(),
        median_done: at(0.5),
        p90_done: at(0.9),
        rejected,
        banned_links: peers.iter().map(|q| q.banned.len()).sum(),
        from_peers,
        from_mirrors,
        dht_found,
        tracker_found,
        avg_hops: if lookups == 0 { 0.0 } else { (hops as f64 / lookups as f64 * 100.0).round() / 100.0 },
        curve,
        min_avail,
    }
}

impl Report {
    pub fn to_json(&self) -> Value {
        let served = (self.from_peers + self.from_mirrors).max(1);
        json!({
            "strategy": match self.strategy { Strategy::Rarest => "rarest-first", Strategy::Sequential => "sequential" },
            "leechers": self.leechers,
            "completed": self.completed,
            "median_ticks": self.median_done,
            "p90_ticks": self.p90_done,
            "pieces_rejected": self.rejected,
            "peer_links_banned": self.banned_links,
            "pieces_from_peers": self.from_peers,
            "pieces_from_mirrors": self.from_mirrors,
            "mirror_share_pct": (self.from_mirrors as f64 * 1000.0 / served as f64).round() / 10.0,
            "neighbors_from_dht": self.dht_found,
            "neighbors_from_tracker": self.tracker_found,
            "avg_dht_rounds": self.avg_hops,
            "completion_curve": self.curve,
            "rarest_piece_copies": self.min_avail,
        })
    }
}
