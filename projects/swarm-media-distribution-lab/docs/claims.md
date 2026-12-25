# Claims

- "A piece is accepted when it matches the signed list." | src/content.rs:66 | /api/attack on the live address; cargo test --release
- "The author signs one fingerprint of the whole list." | src/content.rs:30 | renamed and swapped-hash cases refused on the live address
- "Rarest-first keeps scarce pieces moving." | src/swarm.rs:165 | live: 60 of 60; local run with seeds_leave=3 and mirrors_down=4 finished 0
- "Peers are found two ways." | src/swarm.rs:103 | live table: 459 by DHT, 110 by tracker
- "Press **Publish a 256 KiB recording**. You see 64 pieces, a fingerprint of the piece list, the author key, a signature and a magnet link." | src/api.rs:13 | live page: 64 pieces of 4096 bytes
- "Press **Run both strategies**. With the starting values, 60 of 60 peers finish with rarest-first and 0 of 60 with sequential." | src/api.rs:13 | live page with starting values
- "Press **Try the attacks**. The honest copy is accepted and each tampered one is refused with a reason." | src/api.rs:40 | live page: 1 accepted, 5 refused

## Not run

- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
