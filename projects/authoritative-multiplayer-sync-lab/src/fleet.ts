import { checksum, decode, encodeDelta, encodeFull, spawn, stepEnt, toSnap, snapSum, type Ent } from "./world.js";

export interface Server { id: string; region: string; slots: number }
export interface Room { id: string; region: string; players: number }
export interface FleetSpec { servers: Server[]; rooms: Room[]; drain?: string }

export interface Placement { room: string; server: string | null; crossRegion: boolean; reason?: string }
export interface Migration { room: string; from: string; to: string | null; bytes: number; checksumMatch: boolean }

export interface FleetResult {
  placements: Placement[];
  load: { server: string; region: string; used: number; slots: number; pct: number; draining: boolean }[];
  migrations: Migration[];
  queued: string[];
  unmigrated: string[];
}

function roomState(r: Room): Ent[] {
  const ents = Array.from({ length: Math.min(r.players, 200) }, (_, i) => spawn(i));
  for (let t = 1; t <= 30; t++) ents.forEach((e) => stepEnt(e, { seq: t, ax: (e.id + t) % 3 - 1, ay: (e.id * 2 + t) % 3 - 1 }, true));
  return ents;
}

export function place(spec: FleetSpec): FleetResult {
  const used = new Map(spec.servers.map((s) => [s.id, 0]));
  const where = new Map<string, string>();
  const placements: Placement[] = [];
  const queued: string[] = [];
  const pick = (r: Room, skip?: string) => {
    const fits = (s: Server) => s.id !== skip && used.get(s.id)! + r.players <= s.slots;
    const best = (list: Server[]) => list.filter(fits).sort((a, b) => used.get(a.id)! / a.slots - used.get(b.id)! / b.slots || a.id.localeCompare(b.id))[0];
    const local = best(spec.servers.filter((s) => s.region === r.region));
    if (local) return { s: local, cross: false };
    const far = best(spec.servers);
    return far ? { s: far, cross: true } : null;
  };
  for (const r of [...spec.rooms].sort((a, b) => b.players - a.players || a.id.localeCompare(b.id))) {
    const c = pick(r);
    if (!c) {
      placements.push({ room: r.id, server: null, crossRegion: false, reason: "no server has enough free slots" });
      queued.push(r.id);
      continue;
    }
    used.set(c.s.id, used.get(c.s.id)! + r.players);
    where.set(r.id, c.s.id);
    placements.push({ room: r.id, server: c.s.id, crossRegion: c.cross, reason: c.cross ? `no free slots in ${r.region}` : undefined });
  }
  const migrations: Migration[] = [];
  const unmigrated: string[] = [];
  if (spec.drain) {
    for (const r of spec.rooms.filter((x) => where.get(x.id) === spec.drain)) {
      used.set(spec.drain, used.get(spec.drain)! - r.players);
      const c = pick(r, spec.drain);
      const state = roomState(r);
      const wire = encodeFull(toSnap(30, 0, state));
      const back = decode(wire, null);
      const ok = snapSum(back) === checksum(state);
      if (!c) {
        used.set(spec.drain, used.get(spec.drain)! + r.players);
        unmigrated.push(r.id);
        migrations.push({ room: r.id, from: spec.drain, to: null, bytes: wire.length, checksumMatch: ok });
        continue;
      }
      used.set(c.s.id, used.get(c.s.id)! + r.players);
      where.set(r.id, c.s.id);
      migrations.push({ room: r.id, from: spec.drain, to: c.s.id, bytes: wire.length, checksumMatch: ok });
    }
  }
  return {
    placements,
    load: spec.servers.map((s) => ({ server: s.id, region: s.region, used: used.get(s.id)!, slots: s.slots, pct: Math.round((used.get(s.id)! / s.slots) * 100), draining: s.id === spec.drain })),
    migrations,
    queued,
    unmigrated,
  };
}

export function fleetYaml(spec: FleetSpec): string {
  const regions = [...new Set(spec.servers.map((s) => s.region))];
  return regions
    .map((r) => {
      const n = spec.servers.filter((s) => s.region === r);
      return `apiVersion: agones.dev/v1
kind: Fleet
metadata:
  name: dedicated-server-${r}
spec:
  replicas: ${n.length}
  strategy: { type: RollingUpdate, rollingUpdate: { maxSurge: 1, maxUnavailable: 0 } }
  template:
    spec:
      ports: [{ name: game, containerPort: 7777, protocol: UDP }]
      health: { initialDelaySeconds: 20, periodSeconds: 5 }
      template:
        spec:
          terminationGracePeriodSeconds: 120
          containers:
            - name: server
              image: registry.example/game-server:release
              resources: { requests: { cpu: "1", memory: 2Gi }, limits: { cpu: "2", memory: 3Gi } }`;
    })
    .join("\n---\n");
}

export interface BenchRow { entities: number; p50Ms: number; p99Ms: number; budgetMs: number; headroomPct: number; ok: boolean }

export function bench(sizes: number[], tickHz: number, ticks = 100, warm = 30): BenchRow[] {
  const budget = 1000 / tickHz;
  return sizes.map((n) => {
    const ents: Ent[] = Array.from({ length: n }, (_, i) => spawn(i % 4000));
    ents.forEach((e, i) => (e.id = i % 65535));
    let prev = toSnap(0, 0, ents);
    const costs: number[] = [];
    for (let t = 1; t <= ticks + warm; t++) {
      const t0 = performance.now();
      ents.forEach((e) => stepEnt(e, { seq: e.lastSeq, ax: ((e.id + t) % 3) - 1, ay: ((e.id >> 1) + t) % 3 - 1 }, true));
      const cur = toSnap(t, 0, ents);
      for (let c = 0; c < 4; c++) encodeDelta(prev, cur);
      prev = cur;
      if (t > warm) costs.push(performance.now() - t0);
    }
    costs.sort((a, b) => a - b);
    const q = (f: number) => costs[Math.min(costs.length - 1, Math.floor(f * costs.length))];
    return { entities: n, p50Ms: +q(0.5).toFixed(2), p99Ms: +q(0.99).toFixed(2), budgetMs: budget, headroomPct: Math.round((1 - q(0.99) / budget) * 100), ok: q(0.99) < budget * 0.7 };
  });
}
