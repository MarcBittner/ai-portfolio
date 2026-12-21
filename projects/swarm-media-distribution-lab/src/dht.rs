use crate::content::{sha, Hash};
use crate::rng::Rng;
use std::collections::{HashMap, HashSet};

pub const K: usize = 8;
const ALPHA: usize = 3;
const KNOWN: usize = 28;

pub struct Node {
    pub id: Hash,
    pub contacts: Vec<usize>,
    pub store: HashMap<Hash, Vec<usize>>,
    pub online: bool,
}

pub struct Dht {
    pub nodes: Vec<Node>,
}

pub struct Lookup {
    pub closest: Vec<usize>,
    pub rounds: usize,
    pub queried: usize,
    pub timeouts: usize,
}

pub fn xor(a: &Hash, b: &Hash) -> Hash {
    let mut o = [0u8; 32];
    for i in 0..32 {
        o[i] = a[i] ^ b[i];
    }
    o
}

impl Dht {
    pub fn new(n: usize, seed: u64) -> Dht {
        let mut r = Rng::new(seed);
        let mut nodes: Vec<Node> = (0..n)
            .map(|i| Node { id: sha(format!("node-{seed}-{i}").as_bytes()), contacts: vec![], store: HashMap::new(), online: true })
            .collect();
        for i in 0..n {
            let mut set = HashSet::new();
            while set.len() < KNOWN.min(n - 1) {
                let j = r.below(n);
                if j != i {
                    set.insert(j);
                }
            }
            let mut c: Vec<usize> = set.into_iter().collect();
            c.sort();
            nodes[i].contacts = c;
        }
        Dht { nodes }
    }

    pub fn set_offline(&mut self, pct: f64, seed: u64) {
        let mut r = Rng::new(seed ^ 0xD47);
        for n in self.nodes.iter_mut() {
            n.online = !r.chance(pct);
        }
    }

    fn closest_known(&self, node: usize, target: &Hash, extra: &[usize]) -> Vec<usize> {
        let mut v: Vec<usize> = self.nodes[node].contacts.iter().chain(extra.iter()).copied().collect();
        v.sort_by_key(|&j| xor(&self.nodes[j].id, target));
        v.dedup();
        v.truncate(K);
        v
    }

    pub fn lookup(&self, from: usize, target: &Hash) -> Lookup {
        let mut short = self.closest_known(from, target, &[]);
        let mut asked: HashSet<usize> = HashSet::new();
        asked.insert(from);
        let (mut rounds, mut timeouts) = (0, 0);
        loop {
            let batch: Vec<usize> = short.iter().copied().filter(|j| !asked.contains(j)).take(ALPHA).collect();
            if batch.is_empty() {
                break;
            }
            rounds += 1;
            for j in batch {
                asked.insert(j);
                if !self.nodes[j].online {
                    timeouts += 1;
                    short.retain(|&x| x != j);
                    continue;
                }
                let learned = self.closest_known(j, target, &[j]);
                short.extend(learned);
            }
            short.sort_by_key(|&j| xor(&self.nodes[j].id, target));
            short.dedup();
            short.truncate(K);
        }
        Lookup { closest: short, rounds, queried: asked.len() - 1, timeouts }
    }

    pub fn announce(&mut self, peer: usize, from: usize, infohash: &Hash) -> Lookup {
        let l = self.lookup(from, infohash);
        for &j in &l.closest {
            if self.nodes[j].online {
                let e = self.nodes[j].store.entry(*infohash).or_default();
                if !e.contains(&peer) {
                    e.push(peer);
                }
            }
        }
        l
    }

    pub fn get_peers(&self, from: usize, infohash: &Hash) -> (Vec<usize>, Lookup) {
        let l = self.lookup(from, infohash);
        let mut out: Vec<usize> = vec![];
        for &j in &l.closest {
            if self.nodes[j].online {
                if let Some(v) = self.nodes[j].store.get(infohash) {
                    for p in v {
                        if !out.contains(p) {
                            out.push(*p);
                        }
                    }
                }
            }
        }
        (out, l)
    }
}
