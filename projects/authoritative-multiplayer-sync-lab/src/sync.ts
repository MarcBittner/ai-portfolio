import { Input, Snap, baselineOf, checksum, decode, encodeDelta, encodeFull, move, rng, snapSum, spawn, stepEnt, toSnap, type Ent } from "./world.js";

export interface SyncParams {
  seed: number;
  ticks: number;
  tickHz: number;
  latencyMs: number;
  jitterMs: number;
  lossPct: number;
  players: number;
  cheater: boolean;
  validate: boolean;
  dropAt: number;
  dropTicks: number;
  graceTicks: number;
}

export const DEFAULTS: SyncParams = { seed: 7, ticks: 240, tickHz: 20, latencyMs: 80, jitterMs: 20, lossPct: 2, players: 24, cheater: true, validate: true, dropAt: -1, dropTicks: 0, graceTicks: 100 };

interface Packet<T> { at: number; v: T }
interface Up { input: Input; ack: number }
interface Down { bytes: Buffer; tick: number }

export interface SyncResult {
  params: SyncParams;
  series: { t: number; auth: [number, number]; predicted: [number, number]; naive: [number, number]; cheater: [number, number] | null }[];
  corrections: { t: number; dist: number }[];
  stats: {
    corrections: number;
    maxCorrection: number;
    rejectedInputs: number;
    cheaterDistance: number;
    bytesFull: number;
    bytesDelta: number;
    bytesSavedPct: number;
    snapshotsApplied: number;
    desyncs: number;
    recovered: boolean | null;
    epochs: number;
    converged: boolean;
    finalServerChecksum: number;
    finalClientChecksum: number;
  };
}

export function runSync(p: SyncParams): SyncResult {
  const rand = rng(p.seed);
  const tickMs = 1000 / p.tickHz;
  const lat = () => Math.max(0, Math.round((p.latencyMs + (rand() * 2 - 1) * p.jitterMs) / tickMs));
  const lost = () => rand() * 100 < p.lossPct;
  const total = p.ticks + Math.ceil((p.latencyMs + p.jitterMs) / tickMs) * 2 + 6;

  const ents: Ent[] = Array.from({ length: p.players }, (_, i) => spawn(i));
  const A = 0;
  const C = 1;
  let epoch = 0;
  let lastHeard = 0;
  const history = new Map<number, Snap>();
  const sums = new Map<number, number>();
  let ackTick = -1;
  const upQ: Packet<Up>[] = [];
  const cheatUpQ: Packet<Input>[] = [];
  const downQ: Packet<Down>[] = [];
  let lastApplied = 0;
  let clientSnap: Snap | null = null;
  let clientBase = new Map<number, Snap>();
  let pending: Input[] = [];
  let predicted = { x: ents[A].x, y: ents[A].y };
  let seq = 0;
  let cheatSeq = 0;
  let dir = [1, 0];
  const botDir = ents.map(() => [0, 0]);
  const series: SyncResult["series"] = [];
  const corrections: SyncResult["corrections"] = [];
  const st = { rejected: 0, full: 0, delta: 0, applied: 0, desyncs: 0, epochs: 0, cheaterStart: { x: ents[C]?.x ?? 0, y: ents[C]?.y ?? 0 } };
  let naive = { x: ents[A].x, y: ents[A].y };
  const dropped = (t: number) => p.dropAt >= 0 && t >= p.dropAt && t < p.dropAt + p.dropTicks;
  let expired = false;

  for (let t = 1; t <= total; t++) {
    const live = t <= p.ticks;

    for (const pk of downQ.filter((d) => d.at === t).sort((a, b) => a.v.tick - b.v.tick)) {
      if (pk.v.tick <= lastApplied) continue;
      const b = pk.v.bytes;
      const bt = baselineOf(b);
      const base = bt === null ? null : clientBase.get(bt) ?? null;
      if (bt !== null && !base) continue;
      const snap = decode(b, base);
      if (snap.epoch !== (clientSnap?.epoch ?? 0)) {
        pending = [];
        clientBase = new Map();
      }
      lastApplied = snap.tick;
      clientSnap = snap;
      clientBase.set(snap.tick, snap);
      for (const k of [...clientBase.keys()]) if (k < snap.tick - 40) clientBase.delete(k);
      st.applied++;
      if (snapSum(snap) !== sums.get(snap.tick)) st.desyncs++;
      const me = snap.ents.find((e) => e.id === A)!;
      naive = { x: me.x, y: me.y };
      pending = pending.filter((i) => i.seq > me.lastSeq);
      let pos = { x: me.x, y: me.y };
      for (const i of pending) pos = move(pos, i.ax, i.ay);
      const d = Math.hypot(pos.x - predicted.x, pos.y - predicted.y);
      if (d > 0.001) corrections.push({ t, dist: +d.toFixed(3) });
      predicted = pos;
    }

    if (live || t <= p.ticks + 4) {
      if (t % 12 === 1) dir = [[1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 0]][Math.floor(rand() * 6)];
      const inp: Input = live ? { seq: ++seq, ax: dir[0], ay: dir[1] } : { seq: ++seq, ax: 0, ay: 0 };
      predicted = move(predicted, inp.ax, inp.ay);
      pending.push(inp);
      if (!dropped(t) && !lost()) upQ.push({ at: t + lat(), v: { input: inp, ack: lastApplied } });
      if (p.cheater && ents.length > C && live && t > p.ticks / 3) {
        const hack: Input = { seq: ++cheatSeq, ax: 3, ay: 0 };
        if (!lost()) cheatUpQ.push({ at: t + lat(), v: hack });
      }
    }

    const arrived = upQ.filter((u) => u.at === t).sort((a, b) => a.v.input.seq - b.v.input.seq);
    if (arrived.length) {
      if (expired || t - lastHeard > p.graceTicks) {
        epoch++;
        st.epochs++;
        ents[A] = spawn(A);
        history.clear();
        ackTick = -1;
      }
      expired = false;
      lastHeard = t;
    }
    const inA = arrived.map((u) => u.v).filter((u) => u.input.seq > ents[A].lastSeq);
    if (arrived.length) ackTick = Math.max(ackTick, ...arrived.map((u) => u.v.ack));
    const inC = cheatUpQ.filter((u) => u.at === t).map((u) => u.v);
    ents.forEach((e, i) => {
      if (i === A) {
        const last = inA.length ? inA[inA.length - 1].input : null;
        st.rejected += stepEnt(e, last, p.validate) ? 1 : 0;
      } else if (i === C && p.cheater) {
        const last = inC.length ? inC[inC.length - 1] : null;
        st.rejected += stepEnt(e, last, p.validate) ? 1 : 0;
      } else {
        if (t % 9 === i % 9) botDir[i] = rand() < 0.7 ? [0, 0] : [Math.floor(rand() * 3) - 1, Math.floor(rand() * 3) - 1];
        stepEnt(e, { seq: e.lastSeq, ax: botDir[i][0], ay: botDir[i][1] }, true);
      }
    });
    if (t - lastHeard > p.graceTicks) expired = true;

    const snap = toSnap(t, epoch, ents);
    history.set(t, snap);
    sums.set(t, checksum(snap.ents as Ent[]));
    history.delete(t - 128);
    const base = ackTick >= 0 ? history.get(ackTick) : undefined;
    const full = encodeFull(snap);
    const bytes = base && base.epoch === epoch ? encodeDelta(base, snap) : full;
    st.full += full.length;
    st.delta += bytes.length;
    if (!dropped(t) && !lost()) downQ.push({ at: t + lat(), v: { bytes, tick: t } });

    if (live) {
      series.push({
        t,
        auth: [ents[A].x, ents[A].y],
        predicted: [predicted.x, predicted.y],
        naive: [naive.x, naive.y],
        cheater: p.cheater && ents.length > C ? [ents[C].x, ents[C].y] : null,
      });
    }
  }

  const me = ents[A];
  const finalSnap = clientSnap as Snap | null;
  return {
    params: p,
    series,
    corrections,
    stats: {
      corrections: corrections.length,
      maxCorrection: corrections.reduce((m, c) => Math.max(m, c.dist), 0),
      rejectedInputs: st.rejected,
      cheaterDistance: p.cheater && ents.length > C ? +Math.hypot(ents[C].x - st.cheaterStart.x, ents[C].y - st.cheaterStart.y).toFixed(2) : 0,
      bytesFull: st.full,
      bytesDelta: st.delta,
      bytesSavedPct: st.full ? +((1 - st.delta / st.full) * 100).toFixed(1) : 0,
      snapshotsApplied: st.applied,
      desyncs: st.desyncs,
      recovered: p.dropAt >= 0 ? st.epochs === 0 : null,
      epochs: st.epochs,
      converged: Math.hypot(predicted.x - me.x, predicted.y - me.y) < 0.01,
      finalServerChecksum: sums.get(finalSnap?.tick ?? total) ?? 0,
      finalClientChecksum: finalSnap ? snapSum(finalSnap) : 0,
    },
  };
}
