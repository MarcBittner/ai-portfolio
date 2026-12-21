# authoritative-multiplayer-sync-lab

A multiplayer backend in TypeScript on Node: an authoritative server that ticks a shared world, clients that predict and reconcile over a lossy link, delta snapshots, reconnection with state recovery, and room placement onto a fleet of dedicated servers.

**Live:** https://authoritative-multiplayer-sync-lab.demo.tanglement.ai. The network, the players and the fleet are simulated and seeded. No game engine and no cloud account is involved.

## What it shows

1. **Authoritative state sync.** The server steps every entity at 20 Hz and is the only source of truth. The client applies its own inputs at once (prediction), then on each snapshot rewinds to the server state and replays the inputs the server has not yet acknowledged (reconciliation). Pick a preset, change latency, jitter and loss, and watch the corrections and the path the player sees. A second client that sends 3x speed inputs is rejected when the server validates and runs across the map when it trusts the client.
2. **Sessions, reconnection and recovery.** A drop inside the grace window keeps the session: the server resends a delta against the last snapshot the client acknowledged. A drop past the window expires the session, starts a new epoch and resets the client to spawn.
3. **Delta snapshots.** Snapshots are real binary frames, sent as a delta against the last acknowledged tick or in full when no baseline exists. Every decoded snapshot is checksummed against what the server had at that tick; the page shows the mismatch count.
4. **Dedicated-server fleet.** Rooms are packed onto servers by region and utilisation. Draining a server migrates its rooms by serialising each room's state, decoding it and comparing checksums, and says so when a room has nowhere to go. The page also prints the Agones `Fleet` manifest for the regions used.
5. **Tick-cost benchmark.** Measures the world step plus delta encoding for 4 clients at 100 to 2000 entities on the machine serving the page, against the tick budget.

## Technical details

- TypeScript on Node 22, no framework and no runtime dependencies besides the compiler. `src/world.ts` is the world, the step rule, the checksum and the wire format; `src/sync.ts` the tick, link and client simulation; `src/fleet.ts` placement, migration, the manifest and the benchmark.
- The link is a seeded queue with per-packet latency, jitter and loss in both directions; the same seed gives the same run.
- Server input handling: out-of-order and duplicate inputs are dropped by sequence number, an input older than the last accepted is ignored, a missing input holds the last direction for two ticks and then stops the entity.
- Not modelled: the real engine's replication layer, UDP, interest management and encryption.
- `npm test` builds and runs `node --test` (10 tests): determinism, delta round-trip, no checksum mismatch in any preset, validation versus trust, prediction convergence, reconnect inside and past the grace window, drain with and without spare capacity, benchmark shape.
