import type { SyncParams } from "./sync.js";
import type { FleetSpec } from "./fleet.js";

export const SYNC_PRESETS: Record<string, { title: string; note: string; params: Partial<SyncParams> }> = {
  lan: { title: "Good connection", note: "40 ms, no loss: prediction hides the round trip and the server never disagrees.", params: { latencyMs: 40, jitterMs: 5, lossPct: 0, cheater: false } },
  ocean: { title: "Cross-ocean with a speed hacker", note: "180 ms, 3% loss. A second client sends 3x speed inputs. Toggle server validation to see the difference.", params: { latencyMs: 180, jitterMs: 40, lossPct: 3, cheater: true, validate: true } },
  trust: { title: "Same, but the server trusts clients", note: "Validation off: the hacker's entity crosses the map while the honest client sees no error at all.", params: { latencyMs: 180, jitterMs: 40, lossPct: 3, cheater: true, validate: false } },
  drop: { title: "Drop inside the grace window", note: "A 3 s outage with a 5 s grace window: the session survives, state is recovered from a delta against the last acked snapshot.", params: { latencyMs: 90, jitterMs: 20, lossPct: 1, cheater: false, dropAt: 80, dropTicks: 60, graceTicks: 100 } },
  expire: { title: "Drop past the grace window", note: "A 6 s outage with a 2 s grace window: the session expires, the server starts a new epoch and the client is reset to spawn.", params: { latencyMs: 90, jitterMs: 20, lossPct: 1, cheater: false, dropAt: 60, dropTicks: 120, graceTicks: 40 } },
};

export const FLEET_PRESETS: Record<string, { title: string; spec: FleetSpec }> = {
  alpha: {
    title: "Alpha night, 3 regions",
    spec: {
      servers: [
        { id: "use1-a", region: "us-east", slots: 64 }, { id: "use1-b", region: "us-east", slots: 64 },
        { id: "usw2-a", region: "us-west", slots: 64 }, { id: "euw1-a", region: "eu-west", slots: 48 },
      ],
      rooms: [
        { id: "r1", region: "us-east", players: 24 }, { id: "r2", region: "us-east", players: 24 }, { id: "r3", region: "us-east", players: 16 },
        { id: "r4", region: "us-west", players: 32 }, { id: "r5", region: "us-west", players: 16 }, { id: "r6", region: "eu-west", players: 40 },
      ],
      drain: "use1-a",
    },
  },
  full: {
    title: "Over capacity, drain with nowhere to go",
    spec: {
      servers: [{ id: "use1-a", region: "us-east", slots: 48 }, { id: "use1-b", region: "us-east", slots: 48 }],
      rooms: [
        { id: "r1", region: "us-east", players: 40 }, { id: "r2", region: "us-east", players: 40 }, { id: "r3", region: "eu-west", players: 16 },
      ],
      drain: "use1-a",
    },
  },
};
