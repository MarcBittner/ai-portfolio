use crate::rng::Rng;
use ed25519_dalek::{Signer, SigningKey, Verifier, VerifyingKey, Signature};
use sha2::{Digest, Sha256};

pub type Hash = [u8; 32];

pub fn sha(data: &[u8]) -> Hash {
    let mut h = Sha256::new();
    h.update(data);
    h.finalize().into()
}

#[derive(Clone)]
pub struct Manifest {
    pub name: String,
    pub piece_len: usize,
    pub size: usize,
    pub piece_hashes: Vec<Hash>,
    pub root: Hash,
    pub author: [u8; 32],
    pub sig: [u8; 64],
}

pub fn make_media(seed: u64, size: usize) -> Vec<u8> {
    let mut r = Rng::new(seed);
    (0..size).map(|_| (r.next() >> 24) as u8).collect()
}

pub fn root_of(name: &str, piece_len: usize, size: usize, hashes: &[Hash]) -> Hash {
    let mut h = Sha256::new();
    h.update(name.as_bytes());
    h.update((piece_len as u64).to_be_bytes());
    h.update((size as u64).to_be_bytes());
    for p in hashes {
        h.update(p);
    }
    h.finalize().into()
}

pub fn signing_key(seed: u64) -> SigningKey {
    SigningKey::from_bytes(&sha(format!("demo-author-{seed}").as_bytes()))
}

pub fn publish(name: &str, data: &[u8], piece_len: usize, key: &SigningKey) -> Manifest {
    let piece_hashes: Vec<Hash> = data.chunks(piece_len).map(sha).collect();
    let root = root_of(name, piece_len, data.len(), &piece_hashes);
    Manifest {
        name: name.to_string(),
        piece_len,
        size: data.len(),
        piece_hashes,
        root,
        author: key.verifying_key().to_bytes(),
        sig: key.sign(&root).to_bytes(),
    }
}

pub fn verify_manifest(m: &Manifest) -> Result<(), String> {
    if root_of(&m.name, m.piece_len, m.size, &m.piece_hashes) != m.root {
        return Err("root hash does not match the piece list".into());
    }
    let vk = VerifyingKey::from_bytes(&m.author).map_err(|_| "bad author key".to_string())?;
    vk.verify(&m.root, &Signature::from_bytes(&m.sig))
        .map_err(|_| "signature does not verify against the author key".to_string())
}

pub fn verify_piece(m: &Manifest, idx: usize, bytes: &[u8]) -> bool {
    m.piece_hashes.get(idx).map_or(false, |h| *h == sha(bytes))
}

pub fn magnet(m: &Manifest) -> String {
    format!("magnet:?xt=urn:sha256:{}&dn={}&pk={}", hex::encode(m.root), m.name, hex::encode(m.author))
}
