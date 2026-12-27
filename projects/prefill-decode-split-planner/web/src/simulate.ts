/** Request by request: servers that batch continuously, together or split by phase. */

import { kvRoom, stepCost, transferSeconds, type Cost, type Server, type Step } from "./hardware";
import type { Request } from "./traffic";

export type Layout =
  /** Each server does both. `chunk` is the largest number of tokens in one step. */
  | { kind: "together"; servers: number; chunk: number }
  | { kind: "split"; prefill: number; decode: number };

export interface Links {
  /** Network per GPU, each way. A server has as many links as GPUs. */
  gbit: number;
  /** Send each layer as soon as it is computed, instead of all of them at the end. */
  streamed: boolean;
}

export interface Failure {
  role: "prefill" | "decode";
  at: number;
  /** Seconds until the server is back. */
  down: number;
  /** Prefill servers keep a sent KV cache until the request ends, so that it can be sent again. */
  keepCopy: boolean;
}

export interface Limits {
  ttft: number;
  tpot: number;
}

export type Hit = "" | "sent again" | "recomputed" | "queued again";

export interface Served {
  arrive: number;
  first: number;
  finish: number;
  output: number;
  /** Silence a client saw in the middle of an answer because a server died. */
  pause: number;
  /** Where the time to the first token went. */
  queued: number;
  prefilled: number;
  moved: number;
  hit: Hit;
}

export interface Outcome {
  /** Requests that arrived after the warm-up, in order of arrival. */
  requests: Served[];
  late: number;
  /** Decoding requests waited for prompts in the same step: seconds, summed over requests. */
  interference: number;
  decodeSeconds: number;
  decodeTokens: number;
  busy: { prefill: Cost; decode: Cost };
  recomputedTokens: number;
  /** Requests that do not fit in the KV memory of an empty server. */
  tooLarge: number;
}

/** Tokens per step of a server that only does prefill. */
export const PREFILL_BATCH = 8192;
const MAX_RUNNING = 256;
const TRANSFER_SETUP = 0.003;

interface Job {
  r: Request;
  served: Served;
  /** The KV to compute: `todo` tokens after `past` that are already there. */
  past: number;
  todo: number;
  done: number;
  given: number;
  lastToken: number;
  room: number;
  started: number;
  /** Prefill server that holds the KV of this request, in flight or as a copy. */
  source: Node | null;
}

interface Node {
  role: "both" | "prefill" | "decode";
  up: boolean;
  epoch: number;
  queue: Job[];
  /** Tokens still to compute in the queue: what the router looks at. */
  waiting: number;
  running: Set<Job>;
  /** KV tokens read by one decode step. */
  context: number;
  used: number;
  steps: number;
  stepping: boolean;
  lastStep: number;
  /** Requests by the step in which they get their last token. */
  ends: Map<number, Job[]>;
  linkFree: number;
  /** Requests on their way in, for a decode server. */
  incoming: Set<Job>;
  copies: Set<Job>;
}

class Heap<T> {
  private a: { t: number; n: number; v: T }[] = [];
  private n = 0;
  get size() { return this.a.length; }
  push(t: number, v: T) {
    const a = this.a, e = { t, n: this.n++, v };
    let i = a.push(e) - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (a[p].t < e.t || (a[p].t === e.t && a[p].n < e.n)) break;
      a[i] = a[p]; i = p;
    }
    a[i] = e;
  }
  pop() {
    const a = this.a, top = a[0], e = a.pop()!;
    if (a.length) {
      let i = 0;
      for (;;) {
        let c = 2 * i + 1;
        if (c >= a.length) break;
        if (c + 1 < a.length && (a[c + 1].t < a[c].t || (a[c + 1].t === a[c].t && a[c + 1].n < a[c].n))) c++;
        if (e.t < a[c].t || (e.t === a[c].t && e.n < a[c].n)) break;
        a[i] = a[c]; i = c;
      }
      a[i] = e;
    }
    return top;
  }
}

const zero = (): Cost => ({ seconds: 0, compute: 0, memory: 0, between: 0 });
const add = (a: Cost, b: Cost) => { a.seconds += b.seconds; a.compute += b.compute; a.memory += b.memory; a.between += b.between; };

export const onTime = (r: Served, l: Limits) =>
  r.first - r.arrive <= l.ttft && (r.output < 2 || (r.finish - r.first) / (r.output - 1) <= l.tpot);

/** How long requests keep coming. The first part only fills the servers and is not counted. */
export function span(trace: Request[], rate: number, limits: Limits) {
  const output = trace.reduce((s, r) => s + r.output, 0) / trace.length;
  // Long enough for several generations of answers, for a queue to grow past the first-token limit,
  // and for the whole trace after the warm-up: a burst late in a log must not be missed.
  const whole = (4 / 3) * (trace[trace.length - 1].at + 1);
  const seconds = Math.max(10, 5 * output * limits.tpot, 4 * limits.ttft, 200 / rate, whole / rate);
  return { seconds, warmUp: seconds / 4 };
}

/**
 * The trace is played in a loop, squeezed to the rate, for the whole span: a short burst would
 * flatter any layout. `giveUp` stops the run once that many requests are late.
 */
export function simulate(
  server: Server, layout: Layout, links: Links, trace: Request[], rate: number, limits: Limits,
  { failure, giveUp = Infinity, length }: { failure?: Failure; giveUp?: number; length?: { seconds: number; warmUp: number } } = {},
): Outcome {
  const { seconds, warmUp } = length ?? span(trace, rate, limits);
  const loop = trace[trace.length - 1].at + 1;
  const room = kvRoom(server);
  const node = (role: Node["role"]): Node => ({
    role, up: true, epoch: 0, queue: [], waiting: 0, running: new Set(), context: 0, used: 0, steps: 0,
    stepping: false, lastStep: 0, ends: new Map(), linkFree: 0, incoming: new Set(), copies: new Set(),
  });
  const many = (n: number, role: Node["role"]) => Array.from({ length: n }, () => node(role));
  const entry = layout.kind === "together" ? many(layout.servers, "both") : many(layout.prefill, "prefill");
  const decoders = layout.kind === "together" ? [] : many(layout.decode, "decode");
  const chunk = layout.kind === "together" ? layout.chunk : PREFILL_BATCH;
  const out: Outcome = {
    requests: [], late: 0, interference: 0, decodeSeconds: 0, decodeTokens: 0,
    busy: { prefill: zero(), decode: zero() }, recomputedTokens: 0, tooLarge: 0,
  };
  const events = new Heap<() => void>();
  let parked: Job[] = []; // prefill is done, but no decode server has room
  let stranded: Job[] = []; // no server is up that could take them
  let now = 0;

  const kv = (job: Job) => job.past + job.todo;
  const load = (n: Node) => n.waiting + 16 * n.running.size;

  function enter(job: Job, target?: Node) {
    const n = target ?? entry.filter((e) => e.up).reduce<Node | null>((best, e) => (!best || load(e) < load(best) ? e : best), null);
    if (!n) { stranded.push(job); return; }
    job.done = 0;
    n.queue.push(job);
    n.waiting += job.todo;
    wake(n);
  }

  const wake = (n: Node) => { if (n.up && !n.stepping) step(n); };

  function step(n: Node) {
    const parts: { job: Job; tokens: number }[] = [];
    const s: Step = { prompt: 0, promptLooks: 0, promptPast: 0, decodes: n.running.size, context: n.context };
    let left = chunk - s.decodes;
    for (const job of n.queue) {
      if (left <= 0 || n.running.size + parts.length >= MAX_RUNNING) break;
      if (!job.room) {
        // A server that also decodes sets room aside for the whole answer.
        const wanted = kv(job) + (n.role === "both" ? job.r.output - job.given : 0);
        if (n.used + wanted > room) evictCopies(n, n.used + wanted - room);
        if (n.used + wanted > room) break;
        job.room = wanted;
        n.used += wanted;
        job.started = now;
      }
      const tokens = Math.min(left, job.todo - job.done), past = job.past + job.done;
      s.prompt += tokens;
      s.promptLooks += tokens * (past + tokens / 2);
      s.promptPast += past;
      left -= tokens;
      parts.push({ job, tokens });
    }
    if (!s.prompt && !s.decodes) return;
    n.stepping = true;
    const cost = stepCost(server, s);
    if (s.decodes) {
      const alone = s.prompt ? stepCost(server, { prompt: 0, promptLooks: 0, promptPast: 0, decodes: s.decodes, context: s.context }) : cost;
      add(out.busy.decode, alone);
      out.interference += (cost.seconds - alone.seconds) * s.decodes;
      out.decodeSeconds += cost.seconds * s.decodes;
      out.decodeTokens += s.decodes;
      add(out.busy.prefill, {
        seconds: cost.seconds - alone.seconds, compute: cost.compute - alone.compute,
        memory: cost.memory - alone.memory, between: cost.between - alone.between,
      });
    } else add(out.busy.prefill, cost);
    const epoch = n.epoch;
    events.push(now + cost.seconds, () => { if (n.epoch === epoch) endStep(n, parts); });
  }

  function endStep(n: Node, parts: { job: Job; tokens: number }[]) {
    n.steps++;
    n.lastStep = now;
    n.context += n.running.size;
    for (const job of n.ends.get(n.steps) ?? []) leave(n, job);
    n.ends.delete(n.steps);
    for (const { job, tokens } of parts) {
      job.done += tokens;
      n.waiting -= tokens;
      if (job.done < job.todo) continue;
      n.queue.splice(n.queue.indexOf(job), 1);
      job.served.prefilled += now - job.started;
      if (n.role === "both") join(n, job);
      else { job.source = n; place(job); }
    }
    // Only now may the next step start: a wake-up inside the loops above would run on half-updated state.
    n.stepping = false;
    if (n.role === "decode") unpark();
    wake(n);
  }

  /** The step that ends a prompt also makes one token; from here on it is one per step. */
  function join(n: Node, job: Job) {
    if (job.given === 0) {
      job.served.first = now;
      job.served.queued = now - job.served.arrive - job.served.prefilled - job.served.moved;
    } else job.served.pause = Math.max(job.served.pause, now - job.lastToken);
    job.given++;
    if (job.given >= job.r.output) { release(n, job); finish(job); return; }
    n.running.add(job);
    n.context += kv(job);
    const end = n.steps + job.r.output - job.given;
    n.ends.set(end, [...(n.ends.get(end) ?? []), job]);
    wake(n);
  }

  function release(n: Node, job: Job) {
    n.used -= job.room;
    job.room = 0;
  }

  function leave(n: Node, job: Job) {
    n.running.delete(job);
    n.context -= kv(job) + job.r.output - job.given;
    release(n, job);
    finish(job);
  }

  function finish(job: Job) {
    job.served.finish = now;
    if (job.served.arrive >= warmUp && !onTime(job.served, limits)) out.late++;
    if (job.source) forget(job);
  }

  /** The prefill server lets go of the KV it holds for this request. */
  function forget(job: Job) {
    const n = job.source!;
    job.source = null;
    n.copies.delete(job);
    n.used -= kv(job);
    wake(n);
  }

  /** Copies are a courtesy: they go first when a new prompt needs the memory. */
  function evictCopies(n: Node, tokens: number) {
    for (const job of n.copies) {
      if (tokens <= 0) return;
      tokens -= kv(job);
      job.source = null;
      n.copies.delete(job);
      n.used -= kv(job);
    }
  }

  /** Send the KV to the decode server with the most room. */
  function place(job: Job) {
    const src = job.source!;
    job.room = 0; // from here on the room is counted at the decode server
    const wanted = kv(job) + job.r.output - job.given;
    const dst = decoders.filter((d) => d.up && d.used + wanted <= room).reduce<Node | null>((b, d) => (!b || d.used < b.used ? d : b), null);
    if (!dst) { parked.push(job); return; }
    job.room = wanted;
    dst.used += wanted;
    dst.incoming.add(job);
    const whole = transferSeconds(server.model, kv(job), links.gbit * server.gpus);
    const free = Math.max(src.linkFree, dst.linkFree);
    // Streaming sends the early layers while the later ones are still being computed.
    const ahead = links.streamed ? Math.max(0, now - Math.max(job.started, free)) : 0;
    const start = Math.max(now, free);
    const end = start + Math.max(whole / server.model.layers, whole - ahead) + TRANSFER_SETUP;
    src.linkFree = dst.linkFree = end;
    const epochs = [src.epoch, dst.epoch], ready = now;
    events.push(end, () => {
      if (src.epoch !== epochs[0] || dst.epoch !== epochs[1]) return;
      dst.incoming.delete(job);
      job.served.moved += now - ready;
      if (failure?.keepCopy) src.copies.add(job); else forget(job);
      join(dst, job);
    });
  }

  function unpark() {
    const waiting = parked;
    parked = [];
    waiting.forEach(place);
  }

  /** Start over from the prompt and what the client already has. */
  function recompute(job: Job, cached: number) {
    job.served.hit = "recomputed";
    job.room = 0;
    job.source = null;
    job.past = Math.min(cached, job.r.prompt + job.given - 1);
    job.todo = job.r.prompt + job.given - job.past;
    out.recomputedTokens += job.todo;
    enter(job);
  }

  function crash(n: Node) {
    n.up = false;
    n.epoch++;
    const { queue, running, incoming, copies } = n;
    for (const job of running) {
      job.lastToken = n.lastStep;
      job.given = job.r.output - [...n.ends].find(([, jobs]) => jobs.includes(job))![0] + n.steps;
    }
    Object.assign(n, { queue: [], waiting: 0, running: new Set(), context: 0, used: 0, stepping: false, ends: new Map(), incoming: new Set(), copies: new Set() });
    for (const job of copies) job.source = null;
    if (n.role !== "decode") {
      // Prefix caches of a dead server are gone with it.
      for (const job of queue) {
        job.served.hit ||= "queued again";
        job.room = 0;
        job.todo += job.past;
        job.past = 0;
        enter(job);
      }
      for (const job of running) recompute(job, 0);
      for (const d of decoders) for (const job of [...d.incoming]) {
        if (job.source !== n) continue;
        d.incoming.delete(job);
        release(d, job);
        recompute(job, 0);
      }
      const lost = parked.filter((job) => job.source === n);
      parked = parked.filter((job) => job.source !== n);
      for (const job of lost) recompute(job, 0);
    } else {
      for (const job of incoming) { job.served.hit = "sent again"; place(job); }
      for (const job of running) {
        const src = job.source;
        if (!src) { recompute(job, job.r.cached); continue; }
        // The copy covers the prompt; only the answer so far is computed again, on top of it.
        const held = kv(job);
        src.copies.delete(job);
        src.used -= held;
        job.source = null;
        job.served.hit = "sent again";
        job.room = 0;
        job.past = held;
        job.todo = Math.max(1, job.r.prompt + job.given - held);
        out.recomputedTokens += job.todo;
        enter(job, src);
      }
    }
    events.push(now + failure!.down, () => {
      n.up = true;
      n.linkFree = now;
      const waiting = stranded;
      stranded = [];
      if (n.role === "decode") unpark();
      waiting.forEach((job) => enter(job));
    });
  }

  function next(i: number) {
    const r = trace[i % trace.length];
    const at = (r.at + loop * Math.floor(i / trace.length)) / rate;
    if (at > seconds) return;
    events.push(at, () => {
      next(i + 1);
      if (r.prompt + r.output > room) { if (at >= warmUp) out.tooLarge++; return; }
      const served: Served = { arrive: at, first: 0, finish: 0, output: r.output, pause: 0, queued: 0, prefilled: 0, moved: 0, hit: "" };
      if (at >= warmUp) out.requests.push(served);
      enter({ r, served, past: r.cached, todo: r.prompt - r.cached, done: 0, given: 0, lastToken: 0, room: 0, started: 0, source: null });
    });
  }
  next(0);
  if (failure) {
    const target = failure.role === "decode" ? decoders[0] : entry[0];
    if (target) events.push(failure.at, () => crash(target));
  }
  while (events.size && out.late <= giveUp) {
    const e = events.pop();
    now = e.t;
    e.v();
  }
  out.requests = out.requests.filter((r) => r.finish > 0);
  return out;
}
