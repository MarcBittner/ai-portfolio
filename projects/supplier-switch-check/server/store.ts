import { readFileSync } from "node:fs";
import { join } from "node:path";
import pg from "pg";
import type { DefinitionChoice, LenderRule, Result } from "./exchange.js";
import { sha256 } from "./importers/index.js";
import type { Entry, Rules } from "./importers/types.js";
import { ROOT } from "./paths.js";
import type { SamplePair } from "./sample/generate.js";

export interface RunOptions {
  kind: "suppliers" | "definitions"; rules: Rules; left: DefinitionChoice; right: DefinitionChoice; lender_rule: LenderRule;
  fetched_on: string; previous: string | null;
}
export interface Saved { person: string; result: Result; result_hash: string; fixed_by_rules: boolean | null; milliseconds: number; calculated_by: string }
export interface Raw { body: string; sha256: string }
export interface RunRow { id: string; options: RunOptions; shared: boolean; state: "open" | "done" | "failed"; report: unknown }

/** What a run needs from the place its people and results live in. */
export interface Store {
  createRun(id: string, options: RunOptions, shared: boolean): Promise<number>;
  run(id: string): Promise<RunRow | null>;
  /** Takes up to `n` people nobody holds, or whose holder let the lease run out. */
  claim(run: string, by: string, n: number, leaseMs: number): Promise<string[]>;
  raw(person: string): Promise<{ current: Raw; next: Raw } | null>;
  /** False when this run already had a result for this person. */
  save(run: string, saved: Saved): Promise<boolean>;
  open(run: string): Promise<number>;
  finish(run: string, state: "done" | "failed", report: unknown): Promise<void>;
  results(run: string): Promise<Saved[]>;
  result(run: string, person: string): Promise<Saved | null>;
  deleteRun(run: string): Promise<void>;
}

const COLUMNS = "person, result, result_hash, fixed_by_rules, milliseconds, calculated_by";

export class PgStore implements Store {
  private constructor(readonly pool: pg.Pool) {}

  static async connect(url: string): Promise<PgStore> {
    const pool = new pg.Pool({ connectionString: url, max: 8 });
    pool.on("error", () => undefined);
    await pool.query(readFileSync(join(ROOT, "server/schema.sql"), "utf8"));
    return new PgStore(pool);
  }

  async loadSample(people: Iterable<SamplePair>): Promise<void> {
    const c = await this.pool.connect();
    try {
      await c.query("begin");
      await c.query("delete from runs where shared");
      const names: string[] = [];
      for (const p of people) {
        names.push(p.person);
        await c.query("insert into people values ($1) on conflict do nothing", [p.person]);
        for (const [side, entry] of [["current", p.current], ["new", p.next]] as const) {
          const body = JSON.stringify(entry);
          await c.query("insert into raw_payloads values ($1, $2, $3, $4) on conflict (person, side) do update set body = excluded.body, sha256 = excluded.sha256",
            [p.person, side, body, sha256(body)]);
        }
      }
      await c.query("delete from people where person <> all($1)", [names]);
      await c.query("commit");
    } catch (e) {
      await c.query("rollback");
      throw e;
    } finally { c.release(); }
  }

  async createRun(id: string, options: RunOptions, shared: boolean): Promise<number> {
    const r = await this.pool.query(
      `with r as (insert into runs (id, options, shared) values ($1, $2, $3) returning id)
       insert into work_items (run_id, person) select r.id, people.person from r, people`, [id, JSON.stringify(options), shared]);
    return r.rowCount ?? 0;
  }
  async run(id: string): Promise<RunRow | null> {
    return (await this.pool.query<RunRow>("select id, options, shared, state, report from runs where id = $1", [id])).rows[0] ?? null;
  }
  /** Runs a stopped server left open. Their finished people stay finished. */
  async unfinished(): Promise<RunRow[]> {
    return (await this.pool.query<RunRow>("select id, options, shared, state, report from runs where state = 'open' order by created_at")).rows;
  }
  async claim(run: string, by: string, n: number, leaseMs: number): Promise<string[]> {
    const r = await this.pool.query<{ person: string }>(
      `update work_items w set leased_by = $2, leased_until = now() + $4 * interval '1 millisecond', attempts = attempts + 1
       from (select run_id, person from work_items
             where run_id = $1 and not done and (leased_until is null or leased_until < now())
             order by person limit $3 for update skip locked) free
       where w.run_id = free.run_id and w.person = free.person returning w.person`, [run, by, n, leaseMs]);
    return r.rows.map((x) => x.person).sort();
  }
  async raw(person: string) {
    const r = await this.pool.query<Raw & { side: string }>("select side, body, sha256 from raw_payloads where person = $1", [person]);
    const [current, next] = ["current", "new"].map((s) => r.rows.find((x) => x.side === s));
    return current && next ? { current, next } : null;
  }
  async save(run: string, s: Saved): Promise<boolean> {
    const r = await this.pool.query<{ saved: boolean }>(
      `with s as (insert into results values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11) on conflict do nothing returning 1),
            w as (update work_items set done = true, leased_until = null where run_id = $1 and person = $2)
       select exists (select 1 from s) as saved`,
      [run, s.person, JSON.stringify(s.result), s.result_hash, s.result.left.raw_hash, s.result.right.raw_hash, s.result.right.rules_hash,
        s.result.right.definition_hash, s.fixed_by_rules, s.milliseconds, s.calculated_by]);
    return r.rows[0]!.saved;
  }
  async open(run: string): Promise<number> {
    return Number((await this.pool.query("select count(*) n from work_items where run_id = $1 and not done", [run])).rows[0].n);
  }
  async finish(run: string, state: "done" | "failed", report: unknown): Promise<void> {
    await this.pool.query("update runs set state = $2, report = $3 where id = $1", [run, state, JSON.stringify(report)]);
  }
  async results(run: string): Promise<Saved[]> {
    return (await this.pool.query<Saved>(`select ${COLUMNS} from results where run_id = $1 order by person`, [run])).rows;
  }
  async result(run: string, person: string): Promise<Saved | null> {
    return (await this.pool.query<Saved>(`select ${COLUMNS} from results where run_id = $1 and person = $2`, [run, person])).rows[0] ?? null;
  }
  async deleteRun(run: string): Promise<void> { await this.pool.query("delete from runs where id = $1 and not shared", [run]); }
  /** Runs past their hour, and the oldest finished ones when there are more than `most`. */
  async sweep(maxAgeMs: number, most: number): Promise<string[]> {
    const r = await this.pool.query<{ id: string }>(
      `delete from runs where not shared and state <> 'open' and (created_at < now() - $1 * interval '1 millisecond'
         or id in (select id from runs where not shared order by created_at desc offset $2)) returning id`, [maxAgeMs, most]);
    return r.rows.map((x) => x.id);
  }
  close(): Promise<void> { return this.pool.end(); }
}

/** A visitor's own files. Same rules as the database, but nothing here is ever written anywhere. */
export class MemoryStore implements Store {
  private people = new Map<string, { current: Raw; next: Raw }>();
  private runs = new Map<string, RunRow & { items: Map<string, { until: number; done: boolean }>; results: Map<string, Saved> }>();
  constructor(people: { person: string; current: Entry; next: Entry }[], readonly notes: string[]) {
    const raw = (e: Entry): Raw => { const body = JSON.stringify(e); return { body, sha256: sha256(body) }; };
    for (const p of people) this.people.set(p.person, { current: raw(p.current), next: raw(p.next) });
  }
  async createRun(id: string, options: RunOptions, shared: boolean) {
    this.runs.set(id, { id, options, shared, state: "open", report: null, items: new Map([...this.people.keys()].map((p) => [p, { until: 0, done: false }])), results: new Map() });
    return this.people.size;
  }
  async run(id: string) { return this.runs.get(id) ?? null; }
  async claim(run: string, _by: string, n: number, leaseMs: number) {
    const free = [...(this.runs.get(run)?.items ?? [])].filter(([, i]) => !i.done && i.until < Date.now()).slice(0, n);
    for (const [, item] of free) item.until = Date.now() + leaseMs;
    return free.map(([person]) => person);
  }
  async raw(person: string) { return this.people.get(person) ?? null; }
  async save(run: string, s: Saved) {
    const r = this.runs.get(run);
    if (!r || r.results.has(s.person)) return false;
    r.results.set(s.person, s);
    r.items.get(s.person)!.done = true;
    return true;
  }
  async open(run: string) { return [...(this.runs.get(run)?.items.values() ?? [])].filter((i) => !i.done).length; }
  async finish(run: string, state: "done" | "failed", report: unknown) { Object.assign(this.runs.get(run) ?? {}, { state, report }); }
  async results(run: string) { return [...(this.runs.get(run)?.results.values() ?? [])]; }
  async result(run: string, person: string) { return this.runs.get(run)?.results.get(person) ?? null; }
  async deleteRun(run: string) { this.runs.delete(run); }
  get empty(): boolean { return this.runs.size === 0; }
}
