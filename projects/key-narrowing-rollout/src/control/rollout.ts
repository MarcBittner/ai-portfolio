import type pg from "pg";
import { inTransaction } from "../db.ts";
import { decided, openQuestions, type Answers, type KeyAnalysis } from "../evidence.ts";
import { readGrants, type Grant, type Pair } from "../grants.ts";
import type { KeyState } from "../gateway/handle.ts";
import { writeAudit } from "../platform/pgstore.ts";
import type { GatewayCount } from "./collector.ts";

export const MIN_WATCH_MS = 20_000;
export const MIN_CALLS = 5;

export interface KeyRow { id: string; name: string; state: KeyState; epoch: number; grants: Grant[]; revokedAt: number | null; answers: Answers; watchFrom: number | null; watchedMs: number; callsWatched: number; wouldRefuse: number; liveLast: number | null; liveCalls: number }

export async function keyRows(q: pg.Pool | pg.PoolClient, org: string, name?: string): Promise<KeyRow[]> {
  const { rows } = await q.query(`select k.id, k.name, k.state, k.epoch, k.grants, k.revoked_at, r.answers, r.watch_from, r.watched_ms, l.calls, l.would, a.last, a.calls as live
    from api_key k join rollout r on r.org = k.org and r.key = k.name
    left join lateral (select count(*)::int calls, count(*) filter (where would_refuse <> '[]')::int would from live_call c
      where c.org = k.org and c.key = k.name and c.epoch = k.epoch and c.at >= r.watch_from and c.agent <> 'revoke-check') l on true
    left join lateral (select max(at) as last, count(*)::int calls from live_call c where c.org = k.org and c.key = k.name and c.agent <> 'revoke-check') a on true
    where k.org = $1 and k.customer and ($2::text is null or k.name = $2)`, [org, name ?? null]);
  return rows.map((r) => ({
    id: r.id, name: r.name, state: r.state, epoch: r.epoch, grants: readGrants(r.grants), revokedAt: r.revoked_at?.getTime() ?? null, answers: r.answers,
    watchFrom: r.watch_from?.getTime() ?? null, watchedMs: r.watched_ms, callsWatched: r.calls, wouldRefuse: r.would, liveLast: r.last?.getTime() ?? null, liveCalls: r.live,
  }));
}

export interface Facts { analysis: KeyAnalysis; row: KeyRow; counts: GatewayCount[] }
/** Every reason not to switch this key. Empty means go. */
export function whyNot({ analysis: a, row: k, counts }: Facts): string[] {
  if (k.revokedAt) return ["This key is revoked."];
  if (k.state === "narrowed") return ["This key is already narrowed."];
  if (a.advice === "revoke") return ["Nobody used this key in 90 days. Revoke it."];
  if (a.advice === "split") return ["Two programs share this key. Give each its own key first."];
  if (k.state === "everything") return ["Watch live calls first."];
  const why = counts.filter((c) => !c.complete).map((c) => c.why!);
  const open = openQuestions(a, k.answers);
  if (open.length) why.push(`${open.length} ${open.length === 1 ? "question is" : "questions are"} open. Ask the owner.`);
  if (k.wouldRefuse) why.push(`The new token would have refused ${k.wouldRefuse} of the calls watched.`);
  // The owner has answered for a rare job. It will not run while we watch, so waiting for it proves nothing.
  const rare = a.questions.length > 0 && !open.length;
  if (k.watchedMs < MIN_WATCH_MS) why.push(`Watched ${Math.floor(k.watchedMs / 1000)} of ${MIN_WATCH_MS / 1000} seconds with complete reports.`);
  if (!rare && k.callsWatched < MIN_CALLS) why.push(`Watched ${k.callsWatched} of ${MIN_CALLS} calls.`);
  return why;
}

export class Conflict extends Error {
  reasons: string[];
  constructor(reasons: string[]) { super(reasons.join(" ")); this.reasons = reasons; }
}

const person = (id: string, action: string) => ({ at: Date.now(), action, resourceType: "key", resourceId: id, actorType: "person" as const, keyId: "", graphId: "" });

/** Every step changes state, number and audit log together, and only from the state the person was looking at. */
async function step(pool: pg.Pool, k: KeyRow, org: string, to: { state: KeyState; grants: Grant[]; answers: Answers; watch: boolean; action: string; event: string }) {
  await inTransaction(pool, async (c) => {
    const { rowCount } = await c.query("update api_key set state = $2, grants = $3, epoch = epoch + 1, changed_at = now() where id = $1 and epoch = $4 and state = $5 and revoked_at is null",
      [k.id, to.state, JSON.stringify(to.grants), k.epoch, k.state]);
    if (!rowCount) throw new Conflict(["This key changed a moment ago. Look again."]);
    await c.query("update rollout set answers = $3, watch_from = case when $4 then now() end, watched_ms = 0 where org = $1 and key = $2", [org, k.name, to.answers, to.watch]);
    await writeAudit(c, org, person(k.id, to.action));
    await c.query("insert into event (org, key, kind, detail) values ($1,$2,$3,$4)", [org, k.name, to.event, { lines: to.grants.length }]);
    await c.query("select pg_notify('key_changed', $1)", [k.id]);
  });
}

/** Also the way back by hand: a narrowed key that is watched again has its old rights. */
export async function watch(pool: pg.Pool, org: string, k: KeyRow, a: KeyAnalysis) {
  if (k.revokedAt) throw new Conflict(whyNot({ analysis: a, row: k, counts: [] }));
  if (a.advice === "revoke") throw new Conflict(["Nobody used this key in 90 days. There is nothing to watch."]);
  await step(pool, k, org, { state: "watching", grants: decided(a, k.answers), answers: k.answers, watch: true, action: "key.watch", event: "watching" });
}

export async function narrow(pool: pg.Pool, org: string, facts: Facts) {
  const why = whyNot(facts);
  if (why.length) throw new Conflict(why);
  await step(pool, facts.row, org, { state: "narrowed", grants: facts.row.grants, answers: facts.row.answers, watch: false, action: "key.narrow", event: "narrowed" });
}

export type Answer = { keep: string } | { leave: string } | { prefix: string } | { add: Pair[] };
/** An answer changes the proposal. While a key is watched, the watching starts again: the new rule has not been watched yet. */
export async function answer(pool: pg.Pool, org: string, k: KeyRow, a: KeyAnalysis, given: Answer) {
  if (k.revokedAt || k.state === "narrowed") throw new Conflict(whyNot({ analysis: a, row: k, counts: [] }));
  const w = structuredClone(k.answers), without = (list: string[], x: string) => list.filter((y) => y !== x);
  if ("keep" in given || "leave" in given) {
    const id = "keep" in given ? given.keep : given.leave;
    if (!a.questions.some((q) => q.id === id)) throw new Conflict(["There is no such question."]);
    w.keep = without(w.keep, id); w.leave = without(w.leave, id);
    ("keep" in given ? w.keep : w.leave).push(id);
  } else if ("prefix" in given) {
    if (!a.offers.some((o) => o.grant.resources[0] === given.prefix)) throw new Conflict(["This beginning was not offered."]);
    w.prefixes = [...without(w.prefixes, given.prefix), given.prefix];
  } else w.added.push(...given.add);
  if (k.state === "everything") { await pool.query("update rollout set answers = $3 where org = $1 and key = $2", [org, k.name, w]); return; }
  await step(pool, k, org, { state: "watching", grants: decided(a, w), answers: w, watch: true, action: "key.watch", event: "watching" });
}

export async function revoke(pool: pg.Pool, org: string, k: KeyRow): Promise<void> {
  await inTransaction(pool, async (c) => {
    const { rowCount } = await c.query("update api_key set revoked_at = now(), changed_at = now() where id = $1 and revoked_at is null", [k.id]);
    if (!rowCount) throw new Conflict(["This key is already revoked."]);
    await writeAudit(c, org, person(k.id, "key.revoke"));
    await c.query("select pg_notify('key_changed', $1)", [k.id]);
  });
}
