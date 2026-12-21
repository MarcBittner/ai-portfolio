# swarm-media-distribution-lab

Large videos and music disappear when the one server hosting them does. This lab shows how to keep them available: publish the file as signed, hash-addressed pieces, let peers find each other, and let every client check every byte itself.

**Live:** https://swarm-media-distribution-lab-demo.tanglement.ai (synthetic swarm, no sign-in)

![The five steps of the lab](docs/screenshot.png)

## Try it in three minutes

1. **Publish** a 256 KiB recording. It is cut into 64 pieces, each named by its SHA-256, and the author signs the root over the list (Ed25519). The magnet link carries root and author key.
2. **Find peers.** Twelve peers announce to the nodes closest to the root; a new node looks it up in rounds, skipping nodes that are offline.
3. **Share the pieces.** Sixty peers trade pieces while dropping off and returning. The original seeds leave at tick 12 and the mirrors vanish at tick 20. Rarest-first finishes for all 60; sequential stalls at 50% because the pieces nobody holds are never fetched.
4. **Attack it.** A flipped bit, a swapped piece hash, a renamed file, a damaged signature and a swapped key are each refused with a reason.
5. **Take the servers down.** Three independent servers hold the file; with two down, or one serving corrupt data, the client still ends with a verified file.

## Why it is built this way

- **The client trusts nothing it did not verify.** Every piece is checked against the signed piece list, so a peer or mirror can be wrong or hostile without harm.
- **Piece selection is the availability lever.** Fetching the least-copied piece first keeps every piece alive when seeds leave.
- **Discovery has two paths.** The DHT finds most neighbours and a tracker adds a few, so a node that sees only one still works.

## Run it

```bash
cargo test --release
PORT=8080 cargo run --release        # http://127.0.0.1:8080
```

## Technical details

- Rust 2021, axum, one static page, one container (128 MB), no database; the swarm is a deterministic tick simulation (seeded xorshift), so a run is reproducible.
- `content.rs`: piece hashing, root = SHA-256 over name, sizes and piece hashes, Ed25519 sign/verify, magnet string.
- `dht.rs`: Kademlia-style XOR metric, k=8, alpha=3 iterative lookup, announce and get_peers, offline nodes time out.
- `swarm.rs`: peer, tracker and mirror sources, upload slots, churn, corrupt peers banned per link after a failed hash, rarest-first and sequential selection.
- `api.rs`: `/api/manifest`, `/api/dht`, `/api/swarm`, `/api/attack`, `/api/servers`, `/health`.
- Not modelled: real sockets, NAT traversal, the wire protocol, disk storage.
