import type { Item, Ledger, Other, Outcome, Setup } from "./types";

export type Mishap = "none" | "cut" | "signin";
export type Result = {
  outcome: Map<string, Outcome>; code: Map<string, string>; calls: number; refused: number; othersRefused: Record<string, number>;
  end: number; firstDone: number | null; stopped: "cut" | "signin" | null; load: { t: number; ours: number; others: number }[];
  started: { t: number; key: string; lane: number }[]; ledger: Ledger;
};
type Call = { item: Item | null; other: number; loop: number; lane: number; version: number; parentThere: boolean };
type Event = { t: number; n: number; kind: "end" | "other" | "retry" | "refused" | "pump"; call?: Call; item?: Item };

const WRITES_PARENT = new Set(["itemfulfillment", "invoice", "customerpayment"]);   // these calls change their order or invoice too
const REFUSAL = 1;         // seconds until a refused call comes back, which keeps one of our workers busy
const BACK_OFF = 5, LONGEST = 6 * 3600, DAY = 86400;

class Queue {
  private heap: Event[] = [];
  private n = 0;
  get size() { return this.heap.length; }
  push(e: Omit<Event, "n">) {
    const h = this.heap, x = { ...e, n: this.n++ };
    let i = h.push(x) - 1;
    for (; i && less(x, h[(i - 1) >> 1]); i = (i - 1) >> 1) h[i] = h[(i - 1) >> 1];
    h[i] = x;
  }
  pop(): Event {
    const h = this.heap, top = h[0], x = h.pop()!;
    if (h.length) {
      let i = 0;
      for (;;) {
        let k = 2 * i + 1;
        if (k >= h.length) break;
        if (k + 1 < h.length && less(h[k + 1], h[k])) k++;
        if (!less(h[k], x)) break;
        h[i] = h[k]; i = k;
      }
      h[i] = x;
    }
    return top;
  }
}
const less = (a: Event, b: Event) => a.t < b.t || (a.t === b.t && a.n < b.n);

/** A steady number from 0 to 1 for a key, so that a practice run gives the same result each time. */
export const steady = (key: string) => {
  let h = 2166136261;
  for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
  h ^= h >>> 15; h = Math.imul(h, 2246822507); h ^= h >>> 13;
  return (h >>> 0) / 4294967296;
};
export const secondsFor = (setup: Setup, record: string) => setup.seconds[record] ?? setup.seconds.other ?? 5;
/** Whether an integration runs at a moment, or starts within `ahead` seconds. Its hours repeat each day. */
const isOn = (o: Other, t: number, ahead = 0) => {
  const today = Math.floor(t / DAY) * DAY;
  return [today, today + DAY].some((d) => t + ahead >= o.from + d && t < o.to + d);
};
const nextOn = (o: Other, t: number) => {
  const today = Math.floor(t / DAY) * DAY;
  return t < o.to + today ? Math.max(t, o.from + today) : o.from + today + DAY;
};
export const othersAt = (others: Other[], t: number) => others.reduce((n, o) => n + (isOn(o, t) ? o.calls : 0), 0);
/** Calls we may have open at a moment. An integration that starts within the longest call of ours already counts. */
export function lanesAt(setup: Setup, t: number) {
  const ahead = Math.ceil(Math.max(...Object.values(setup.seconds)) * 1.2);
  const busy = setup.others.reduce((n, o) => n + (isOn(o, t, ahead) ? o.calls : 0), 0);
  return Math.max(0, setup.limit - busy - setup.spare);
}

/** Rank by what must be in first: records of that kind and everything they need, then the longest chain of children. */
function ranks(items: Item[], setup: Setup) {
  const byKey = new Map(items.map((i) => [i.key, i])), first = new Set<string>(), below = new Map<string, number>();
  for (const i of items) {
    if (i.record === setup.first) for (let up: Item | undefined = i; up && !first.has(up.key); up = byKey.get(up.parent)) first.add(up.key);
    let sum = secondsFor(setup, i.record);
    const seen = new Set([i.key]);
    for (let up = byKey.get(i.parent); up && !seen.has(up.key); up = byKey.get(up.parent)) {
      seen.add(up.key);
      if ((below.get(up.key) ?? 0) >= sum) break;
      below.set(up.key, sum); sum += secondsFor(setup, up.record);
    }
  }
  return (i: Item) => (first.has(i.key) ? 1e6 : 0) + (below.get(i.key) ?? 0);
}

/**
 * Plays a rerun against an account with a call limit, second by second. "plan" keeps to the free lanes, sends parents first and
 * never has two calls open on one order or invoice. "all" does what a bulk resubmit does: the list as it is, a fixed number at once.
 */
export function run(items: Item[], setup: Setup, before: Ledger, how: "plan" | "all", mishap: Mishap = "none", exact = false): Result {
  const have = new Map(before.have), q = new Queue();
  const send = how === "plan" ? items.filter((i) => i.action === "send") : items;
  const rank = ranks(send, setup), inBatch = new Map(items.map((i) => [i.key, i]));
  const waiting = how === "plan" ? [...send].sort((a, b) => rank(b) - rank(a)) : [...send];
  const out: Result = {
    outcome: new Map(items.map((i) => [i.key, "waiting"])), code: new Map(), calls: 0, refused: 0,
    othersRefused: Object.fromEntries(setup.others.map((o) => [o.name, 0])), end: setup.start, firstDone: null, stopped: null, load: [],
    started: [], ledger: { have, bad: before.bad },
  };
  // The free slots change only where another integration starts or ends. Without a free one at any of these moments nothing can be sent.
  const turns = setup.others.flatMap((o) => [o.from, o.to].flatMap((t) => [t, t + DAY, t + 2 * DAY])).filter((t) => t > setup.start && t <= setup.start + LONGEST);
  if (how === "plan" && [setup.start, ...turns].every((t) => lanesAt(setup, t) === 0)) return out;
  const SAMPLE = items.length < 100 ? 1 : 5;   // a short run needs a finer picture
  let open = 0, ours = 0, inside = 0, probing = how === "plan" && send.some((i) => i.signIn), next = 0, nextSample = setup.start;
  const later = new Set<string>(), lanes: boolean[] = [], locked = new Set<string>(), version = new Map<string, number>();
  let firstLeft = send.filter((i) => i.record === setup.first && i.needs !== "person").length;
  const cutAt = mishap === "cut" ? Math.ceil(send.length / 2) : Infinity;
  const there = (key: string) => !key || (have.get(key) ?? 0) > 0 || !inBatch.has(key);

  const lockOf = (item: Item) => (WRITES_PARENT.has(item.record) ? item.parent : "");
  const settle = (item: Item, o: Outcome, code = "") => {
    out.outcome.set(item.key, o); if (code) out.code.set(item.key, code);
    if (item.record === setup.first && (o === "in" || o === "exists") && --firstLeft === 0) out.firstDone = out.end;
  };
  const begin = (item: Item, t: number) => {
    out.calls++;
    if (open >= setup.limit) {
      out.refused++;
      if (how === "all") { ours++; settle(item, "failed", "CONCURRENCY_LIMIT_EXCEEDED"); q.push({ t: t + REFUSAL, kind: "refused" }); return; }
      later.add(item.key); q.push({ t: t + BACK_OFF, kind: "retry", item });
      return;
    }
    let lane = lanes.findIndex((used) => !used); if (lane < 0) lane = lanes.length;
    lanes[lane] = true; open++; ours++; inside++;
    out.started.push({ t, key: item.key, lane });
    const lock = lockOf(item);
    if (lock) locked.add(lock);
    const length = secondsFor(setup, item.record) * (exact ? 1 : 0.8 + 0.4 * steady(item.key));
    q.push({ t: t + length, kind: "end", call: { item, other: -1, loop: 0, lane, version: version.get(lock) ?? 0, parentThere: there(item.parent) } });
  };
  const pump = (t: number) => {
    if (out.stopped) return;
    if (how === "all") {
      while (next < waiting.length && ours < setup.naive) begin(waiting[next++], t);
      return;
    }
    const room = probing ? 1 : lanesAt(setup, t);
    for (let i = 0; i < waiting.length && ours < room; i++) {
      const item = waiting[i];
      if (later.has(item.key) || !there(item.parent) || locked.has(lockOf(item))) continue;
      waiting.splice(i, 1);
      begin(item, t); i--;   // a call that starts frees nothing, so the ones before it stay blocked
    }
  };
  const finish = (c: Call, t: number) => {
    const item = c.item!, lock = lockOf(item);
    lanes[c.lane] = false; if (lock) locked.delete(lock); out.end = t;
    if (mishap === "signin") return settle(item, "failed", "INVALID_LOGIN");
    if (before.bad.has(item.key)) return settle(item, "failed", item.code);
    if (!c.parentThere) return settle(item, "failed", "INVALID_KEY_OR_REF");
    const had = have.get(item.key) ?? 0;
    if (had && item.keySent) return settle(item, "exists", "DUP_RCRD");
    if (lock && (version.get(lock) ?? 0) !== c.version) return settle(item, "failed", "RCRD_HAS_BEEN_CHANGED");
    if (lock) version.set(lock, c.version + 1);
    have.set(item.key, had + 1);
    settle(item, had ? "twice" : "in");
  };

  setup.others.forEach((o, i) => { for (let k = 0; k < o.calls; k++) q.push({ t: nextOn(o, setup.start) + (k * o.seconds) / o.calls, kind: "other", call: { item: null, other: i, loop: k, lane: 0, version: 0, parentThere: true } }); });
  for (const t of new Set(turns)) q.push({ t, kind: "pump" });
  q.push({ t: setup.start + 1, kind: "pump" });

  let finished = 0;
  const total = send.length;
  while (q.size) {
    const e = q.pop();
    if (e.t > setup.start + LONGEST) break;
    while (nextSample <= e.t) { out.load.push({ t: nextSample, ours: inside, others: open - inside }); nextSample += SAMPLE; }
    if (e.kind === "other") {
      const o = setup.others[e.call!.other];
      if (!isOn(o, e.t)) { q.push({ ...e, t: nextOn(o, e.t) + (e.call!.loop * o.seconds) / o.calls }); continue; }
      if (open >= setup.limit) { out.othersRefused[o.name]++; q.push({ ...e, t: e.t + BACK_OFF }); } else { open++; q.push({ t: e.t + o.seconds, kind: "end", call: e.call }); }
      continue;
    }
    if (e.kind === "refused") { ours--; out.end = Math.max(out.end, e.t); }
    if (e.kind === "retry") { later.delete(e.item!.key); waiting.unshift(e.item!); }
    if (e.kind === "end") {
      open--;
      if (!e.call!.item) q.push({ t: e.t, kind: "other", call: e.call });
      else {
        ours--; inside--; finished++;
        finish(e.call!, e.t);
        probing = false;
        if (how === "plan" && mishap === "signin") {
          // The first refused sign-in stops the run. Calls that are open at that moment carry the same token and are refused too.
          out.stopped = "signin";
          for (const s of out.started) if (out.outcome.get(s.key) === "waiting") settle(inBatch.get(s.key)!, "failed", "INVALID_LOGIN");
          break;
        }
        if (finished >= cutAt && !out.stopped) {
          out.stopped = "cut"; out.end = e.t;
          // The line drops with calls open. Some of them were saved, and no answer comes back for any.
          for (const s of out.started) if (out.outcome.get(s.key) === "waiting") {
            const item = inBatch.get(s.key)!;
            out.outcome.set(s.key, "unknown");
            if (steady(`${s.key}!`) < 0.6 && !before.bad.has(s.key)) have.set(s.key, (have.get(s.key) ?? 0) + 1);
            out.code.set(item.key, "READ_TIMEOUT");
          }
          break;
        }
      }
    }
    pump(e.t);
    if (out.stopped || (ours === 0 && later.size === 0 && (how === "all" ? next >= total : !waiting.length || (!probing && lanesAt(setup, e.t) > 0 && !waiting.some((i) => there(i.parent)))))) break;
  }
  if (firstLeft > 0 || out.stopped) out.firstDone = null;
  return out;
}

export function count(r: Result, o: Outcome) { let n = 0; for (const x of r.outcome.values()) if (x === o) n++; return n; }
