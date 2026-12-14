import { PGlite } from "@electric-sql/pglite";
import { ADDITIVE, CORPUS, KINDS, TARGET, TOPICS, type Kind, type TopicId } from "./corpus";
import { afford, BUDGETS, LARGE, SMALL, tokensOf, type BudgetId } from "./cost";
import { extractFrom, type Claim } from "./extract";
import { aggregate, gradeClaim, type Finding, type Reason } from "./grade";
import { bm25 } from "./retrieve";

export { TARGET };
export const VISIBILITY = 60;
export const MAX_ATTEMPTS = 3;

export interface Scenario { budget: BudgetId; flaky: boolean; dead: boolean; crash: boolean }
export const parseScenario = (b: unknown): Scenario => {
  const o = (b ?? {}) as Record<string, unknown>;
  return {
    budget: o.budget === "tight" || o.budget === "starved" ? o.budget : "normal",
    flaky: o.flaky === true,
    dead: o.dead === true,
    crash: o.crash === true,
  };
};

const SCHEMA = `
create table runs(id serial primary key, company text not null, budget numeric not null, tick int not null default 0, status text not null default 'running', state jsonb not null);
create table jobs(id serial primary key, run_id int not null, kind text not null, arg text not null default '', status text not null default 'queued', attempts int not null default 0, run_after int not null default 0, locked_at int, error text);
create table ledger(id serial primary key, run_id int not null, stage text not null, tier text not null, tin int not null, tout int not null, usd numeric(12,6) not null);
create table events(id serial primary key, run_id int not null, t int not null, level text not null, msg text not null);
`;

let ready: Promise<PGlite> | null = null;
const db = () => (ready ??= (async () => { const d = new PGlite(); await d.exec(SCHEMA); return d; })());

let chain: Promise<unknown> = Promise.resolve();
export function exclusive<T>(fn: () => Promise<T>): Promise<T> {
  const next = chain.then(fn, fn);
  chain = next.catch(() => undefined);
  return next;
}

interface State {
  docs: string[];
  claims: Claim[];
  graded: { claim: Claim; reason: Reason }[];
  skipped: string[];
  summary: { tier: string; text: string } | null;
}
const emptyState = (): State => ({ docs: [], claims: [], graded: [], skipped: [], summary: null });

interface Job { id: number; kind: string; arg: string; attempts: number }

async function log(d: PGlite, runId: number, t: number, level: "info" | "warn" | "bad", msg: string) {
  await d.query("insert into events(run_id,t,level,msg) values ($1,$2,$3,$4)", [runId, t, level, msg]);
}
async function enqueue(d: PGlite, runId: number, kind: string, arg = "") {
  await d.query("insert into jobs(run_id,kind,arg) values ($1,$2,$3)", [runId, kind, arg]);
}
async function getRun(d: PGlite, runId: number) {
  const r = (await d.query<{ tick: number; budget: string; state: State }>("select tick, budget, state from runs where id=$1", [runId])).rows[0];
  const spent = Number((await d.query<{ s: string }>("select coalesce(sum(usd),0)::text as s from ledger where run_id=$1", [runId])).rows[0].s);
  return { tick: r.tick, budget: Number(r.budget), state: r.state, spent };
}
const count = async (d: PGlite, runId: number, kind: string, statuses?: string[]) =>
  Number((await d.query<{ n: number }>(
    `select count(*)::int as n from jobs where run_id=$1 and kind=$2 ${statuses ? "and status = any($3::text[])" : ""}`,
    statuses ? [runId, kind, statuses] : [runId, kind],
  )).rows[0].n);

async function advance(d: PGlite, runId: number, t: number) {
  const open = async (k: string) => (await count(d, runId, k)) - (await count(d, runId, k, ["done", "dead", "skipped"]));
  if ((await count(d, runId, "plan", ["done"])) && !(await count(d, runId, "fetch")) ) for (const k of KINDS) await enqueue(d, runId, "fetch", k);
  if ((await count(d, runId, "fetch")) && !(await open("fetch")) && !(await count(d, runId, "extract"))) for (const tp of TOPICS) await enqueue(d, runId, "extract", tp.id);
  if ((await count(d, runId, "extract")) && !(await open("extract")) && !(await count(d, runId, "grade"))) await enqueue(d, runId, "grade");
  if ((await count(d, runId, "grade", ["done"])) && !(await count(d, runId, "write"))) await enqueue(d, runId, "write");
  if (await count(d, runId, "write", ["done"])) {
    const { state } = await getRun(d, runId);
    const gaps = (await count(d, runId, "fetch", ["dead"])) + state.skipped.length + (state.summary ? 0 : 1);
    await d.query("update runs set status=$2 where id=$1", [runId, gaps ? "partial" : "complete"]);
    await log(d, runId, t, gaps ? "warn" : "info", gaps ? "run finished PARTIAL: see the gaps listed in the report" : "run finished complete");
  }
}

const SECONDS: Record<string, number> = { plan: 8, fetch: 35, extract: 40, grade: 3, write: 55 };

type Outcome = { ok: true } | { retry: string };

async function handle(d: PGlite, runId: number, job: Job, sc: Scenario): Promise<Outcome> {
  const { tick, budget, state, spent } = await getRun(d, runId);
  const t = tick + SECONDS[job.kind];
  const bill = async (stage: string, want: typeof SMALL, tin: number, tout: number) => {
    const a = afford(spent, budget, want, tin, tout);
    return a && { ...a, stage, tin, tout };
  };
  const commit = async (next: State, status: "done" | "skipped", charge?: { stage: string; model: typeof SMALL; cost: number; tin: number; tout: number }) => {
    await d.transaction(async (tx) => {
      if (charge) await tx.query("insert into ledger(run_id,stage,tier,tin,tout,usd) values ($1,$2,$3,$4,$5,$6)", [runId, charge.stage, charge.model.tier, charge.tin, charge.tout, charge.cost]);
      await tx.query("update runs set state=$2::jsonb, tick=$3::int where id=$1", [runId, JSON.stringify(next), t]);
      await tx.query("update jobs set status=$2, error=null where id=$1", [job.id, status]);
    });
  };

  if (job.kind === "plan") {
    const c = await bill("plan", SMALL, 300, 120);
    await commit(state, "done", c ?? undefined);
    await log(d, runId, t, "info", `plan: ${TOPICS.length} sub-questions, ${KINDS.length} source types`);
    return { ok: true };
  }
  if (job.kind === "fetch") {
    const kind = job.arg as Kind;
    const site = CORPUS.find((x) => x.kind === kind)!.site;
    if ((sc.flaky && kind === "forum" && job.attempts <= 2) || (sc.dead && kind === "reviews")) {
      return { retry: sc.dead && kind === "reviews" ? `HTTP 503 from ${site}` : `HTTP 429 from ${site}` };
    }
    const ids = CORPUS.filter((x) => x.kind === kind).map((x) => x.id);
    await commit({ ...state, docs: [...state.docs, ...ids] }, "done");
    await log(d, runId, t, "info", `fetch ${kind}: ${ids.length} documents`);
    return { ok: true };
  }
  if (job.kind === "extract") {
    const topic = TOPICS.find((x) => x.id === job.arg)!;
    const docs = CORPUS.filter((x) => state.docs.includes(x.id));
    const hits = bm25(`${TARGET} ${topic.query}`, docs, 8);
    const tin = 900 + hits.reduce((n, h) => n + tokensOf(h.doc.text), 0);
    const c = await bill(`extract:${topic.id}`, SMALL, tin, 150);
    if (!c) {
      await commit({ ...state, skipped: [...state.skipped, topic.label] }, "skipped");
      await log(d, runId, t, "warn", `extract ${topic.id}: skipped, budget exhausted (${(budget - spent).toFixed(4)} left, call needs more)`);
      return { ok: true };
    }
    const claims = hits.flatMap((h) => extractFrom(h.doc, topic.id as TopicId));
    await commit({ ...state, claims: [...state.claims, ...claims] }, "done", c);
    await log(d, runId, t, "info", `extract ${topic.id}: ${hits.length} passages retrieved, ${claims.length} claims`);
    return { ok: true };
  }
  if (job.kind === "grade") {
    const docs = CORPUS.filter((x) => state.docs.includes(x.id));
    const graded = state.claims.map((claim) => ({ claim, reason: gradeClaim(claim, docs, TARGET) }));
    await commit({ ...state, graded }, "done");
    const bad = graded.filter((g) => g.reason !== "ok").length;
    await log(d, runId, t, "info", `grade: ${graded.length - bad} claims kept, ${bad} rejected by code`);
    return { ok: true };
  }
  const findings = buildFindings(state);
  const n = Object.values(findings).reduce((a, f) => a + f.length, 0);
  const c = await bill("write", LARGE, 1200 + n * 60, 700);
  if (!c) {
    await commit(state, "done");
    await log(d, runId, t, "warn", "write: no model tier fits the remaining budget, report is the graded claims only");
    return { ok: true };
  }
  const text = TOPICS.filter((tp) => findings[tp.id]?.length).map((tp) => `${tp.label}: ${findings[tp.id][0].value}`).join("; ");
  await commit({ ...state, summary: { tier: c.model.tier, text } }, "done", c);
  await log(d, runId, t, c.model.tier === "large" ? "info" : "warn", `write: summary by ${c.model.tier} tier${c.model.tier === "small" ? " (large tier did not fit the budget)" : ""}`);
  return { ok: true };
}

export function buildFindings(state: State): Record<string, Finding[]> {
  const docs = CORPUS.filter((x) => state.docs.includes(x.id));
  const out: Record<string, Finding[]> = {};
  for (const tp of TOPICS) {
    const ok = state.graded.filter((g) => g.reason === "ok" && g.claim.topic === tp.id).map((g) => g.claim);
    if (ok.length) out[tp.id] = aggregate(ok, docs, ADDITIVE.includes(tp.id));
  }
  return out;
}

async function worker(d: PGlite, runId: number, name: string, sc: Scenario): Promise<"idle" | "crashed"> {
  for (let i = 0; i < 300; i++) {
    const { tick } = await getRun(d, runId);
    const reaped = await d.query<{ id: number }>("update jobs set status='queued', run_after=$2::int where run_id=$1 and status='running' and locked_at <= $2::int - $3::int returning id", [runId, tick, VISIBILITY]);
    if (reaped.rows.length) await log(d, runId, tick, "warn", `${name}: reaped ${reaped.rows.length} job(s) whose lock expired (visibility ${VISIBILITY}s)`);
    const job = await d.transaction(async (tx) => {
      const r = (await tx.query<Job>("select id, kind, arg, attempts from jobs where run_id=$1 and status='queued' and run_after <= $2::int order by id for update skip locked limit 1", [runId, tick])).rows[0];
      if (r) await tx.query("update jobs set status='running', attempts=attempts+1, locked_at=$2::int where id=$1", [r.id, tick]);
      return r && { ...r, attempts: r.attempts + 1 };
    });
    if (!job) {
      const next = (await d.query<{ t: number | null }>("select min(case when status='queued' then run_after else locked_at + $2::int end) as t from jobs where run_id=$1 and status in ('queued','running')", [runId, VISIBILITY])).rows[0].t;
      if (next == null) return "idle";
      await d.query("update runs set tick=$2::int where id=$1", [runId, Math.max(next, tick)]);
      continue;
    }
    if (sc.crash && name === "worker-A" && job.kind === "extract" && job.arg === "coding") {
      await log(d, runId, tick, "bad", `${name} died holding extract:coding (job locked, nothing committed, nothing billed)`);
      return "crashed";
    }
    const out = await handle(d, runId, job, sc);
    if ("retry" in out) {
      const dead = job.attempts >= MAX_ATTEMPTS;
      const wait = 10 * 2 ** job.attempts;
      await d.query("update jobs set status=$2, error=$3, run_after=$4::int where id=$1", [job.id, dead ? "dead" : "queued", out.retry, tick + wait]);
      await log(d, runId, tick, dead ? "bad" : "warn", dead ? `fetch ${job.arg}: ${out.retry}, attempt ${job.attempts}/${MAX_ATTEMPTS}, moved to dead-letter` : `fetch ${job.arg}: ${out.retry}, attempt ${job.attempts}/${MAX_ATTEMPTS}, retry in ${wait}s`);
    }
    await advance(d, runId, (await getRun(d, runId)).tick);
  }
  return "idle";
}

export async function runPipeline(sc: Scenario) {
  return exclusive(async () => {
    const d = await db();
    const run = (await d.query<{ id: number }>("insert into runs(company,budget,state) values ($1,$2,$3::jsonb) returning id", [TARGET, BUDGETS[sc.budget].usd, JSON.stringify(emptyState())])).rows[0];
    await enqueue(d, run.id, "plan");
    await log(d, run.id, 0, "info", `run started for ${TARGET}, budget $${BUDGETS[sc.budget].usd}`);
    if ((await worker(d, run.id, "worker-A", sc)) === "crashed") {
      await log(d, run.id, (await getRun(d, run.id)).tick, "info", "worker-B started");
      await worker(d, run.id, "worker-B", sc);
    }
    return snapshot(d, run.id);
  });
}

async function snapshot(d: PGlite, runId: number) {
  const { tick, budget, state, spent } = await getRun(d, runId);
  const status = (await d.query<{ status: string }>("select status from runs where id=$1", [runId])).rows[0].status;
  const jobs = (await d.query<{ id: number; kind: string; arg: string; status: string; attempts: number; error: string | null }>("select id, kind, arg, status, attempts, error from jobs where run_id=$1 order by id", [runId])).rows;
  const events = (await d.query<{ t: number; level: string; msg: string }>("select t, level, msg from events where run_id=$1 order by id", [runId])).rows;
  const ledger = (await d.query<{ stage: string; tier: string; tin: number; tout: number; usd: number }>("select stage, tier, tin, tout, usd::float8 as usd from ledger where run_id=$1 order by id", [runId])).rows;
  const findings = buildFindings(state);
  const rejected = state.graded.filter((g) => g.reason !== "ok").map((g) => ({ docId: g.claim.docId, topic: g.claim.topic, value: g.claim.value, reason: g.reason, quote: g.claim.quote }));
  const dead = jobs.filter((j) => j.status === "dead").map((j) => String(j.arg));
  return {
    runId, status, seconds: tick, budget, spent, jobs, events, ledger, findings, rejected,
    summary: state.summary,
    gaps: { deadSources: dead, skippedTopics: state.skipped, noSummary: !state.summary },
    docs: CORPUS.filter((x) => state.docs.includes(x.id)).map((x) => ({ id: x.id, site: x.site, year: x.year, company: x.company })),
  };
}
export type Snapshot = Awaited<ReturnType<typeof snapshot>>;
