import { createHash } from "node:crypto";
import pg from "pg";
import { DIMS, embed } from "./embed.js";
import { disagreements, EXTRACT_SYSTEM, parseModelFields, readByRules, type Fields } from "./extract.js";
import type { Ask } from "./llm.js";
import { CLAUSES, PARTICIPANTS, SEED_REQUESTS, type Clause } from "./plan.js";
import { redact } from "./redact.js";
import { check, draftReply, type Outcome, type Route } from "./rules.js";

export const ROLES = ["services", "compliance", "auditor"] as const;
export type Role = (typeof ROLES)[number];
export type Who = { space: string; role: Role };

export class Refused extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export type Step = { agent: string; detail: string; ms: number };
export type Result = Outcome & { fields: Fields; readBy: string; rulesFields: Fields; modelNote: string; clauses: Hit[]; steps: Step[]; reply: string; masked: Record<string, number> };
export type Hit = Clause & { score: number };
export type RequestRow = { id: number; participant: string; name: string; message: string; status: string; route: Route; result: Result };

const SCHEMA = `
create extension if not exists vector;
create table if not exists clauses (id text primary key, title text not null, body text not null, embedding vector(${DIMS}) not null,
  tsv tsvector generated always as (to_tsvector('english', title || ' ' || body)) stored);
create table if not exists spaces (space text primary key, created timestamptz not null default now());
create table if not exists requests (id serial primary key, space text not null references spaces on delete cascade, participant text not null,
  message text not null, status text not null, result jsonb not null);
create table if not exists audit (space text not null references spaces on delete cascade, seq int not null, body jsonb not null,
  prev text not null, hash text not null, primary key (space, seq));
create or replace function audit_no_update() returns trigger language plpgsql as $$ begin raise exception 'audit rows cannot be updated'; end $$;
create or replace trigger audit_append_only before update on audit for each row execute function audit_no_update();
create table if not exists model_calls (id serial primary key, at timestamptz not null default now(), purpose text not null, ms int not null, tier text not null, tokens int, outcome text not null);
`;

const MAX_SPACES = 300;
const MAX_REQUESTS = 40;

export function canonical(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonical).join(",")}]`;
  if (v && typeof v === "object") {
    return `{${Object.entries(v).filter(([, x]) => x !== undefined).sort(([a], [b]) => (a < b ? -1 : 1)).map(([k, x]) => `${JSON.stringify(k)}:${canonical(x)}`).join(",")}}`;
  }
  return JSON.stringify(v);
}
export const link = (prev: string, body: unknown) => createHash("sha256").update(prev + canonical(body)).digest("hex");

export type AuditBody = { at: string; role: string; action: string; request: number | null; detail: string };
export type AuditRow = { seq: number; body: AuditBody; prev: string; hash: string };

export function verifyChain(rows: AuditRow[]): { ok: boolean; rows: number; brokenAt: number | null } {
  let prev = "";
  for (const [i, r] of rows.entries()) {
    if (r.seq !== i + 1 || r.prev !== prev || r.hash !== link(prev, r.body)) return { ok: false, rows: rows.length, brokenAt: r.seq };
    prev = r.hash;
  }
  return { ok: true, rows: rows.length, brokenAt: null };
}

export class Store {
  private pool: pg.Pool;
  private queue = new Map<string, Promise<unknown>>();

  constructor(url: string, private ask?: Ask) {
    this.pool = new pg.Pool({ connectionString: url, max: 6 });
  }

  async init(): Promise<void> {
    await this.pool.query(SCHEMA);
    for (const c of CLAUSES) {
      await this.pool.query(
        "insert into clauses (id, title, body, embedding) values ($1,$2,$3,$4) on conflict (id) do update set title=$2, body=$3, embedding=$4",
        [c.id, c.title, c.body, JSON.stringify(embed(`${c.title} ${c.body}`))],
      );
    }
  }

  async close(): Promise<void> {
    await this.pool.end();
  }

  /** One writer per visitor, so the audit sequence has no gaps or forks. */
  private serial<T>(space: string, work: () => Promise<T>): Promise<T> {
    const next = (this.queue.get(space) ?? Promise.resolve()).then(work, work);
    const tail = next.catch(() => undefined);
    this.queue.set(space, tail);
    void tail.then(() => this.queue.get(space) === tail && this.queue.delete(space));
    return next;
  }

  /** Vector and keyword search over the plan document, both in PostgreSQL. */
  async search(query: string, limit = 4): Promise<Hit[]> {
    const { rows } = await this.pool.query(
      `with q as (select replace(plainto_tsquery('english', $2)::text, '&', '|')::tsquery as words)
       select id, title, body, (coalesce(1 - (embedding <=> $1), 0) + 2 * ts_rank(tsv, q.words))::float8 as score
       from clauses, q order by score desc, id limit $3`,
      [JSON.stringify(embed(query)), query.slice(0, 600), limit],
    );
    return rows;
  }

  async model(purpose: string, system: string, prompt: string, visitor: string, maxTokens: number, judge: (text: string) => string | null): Promise<{ text: string | null; note: string }> {
    if (!this.ask) return { text: null, note: "no model configured" };
    const start = Date.now();
    let tier = "none";
    let tokens: number | null = null;
    let outcome = "used";
    let text: string | null = null;
    let note = "";
    try {
      const r = await this.ask(system, prompt, visitor, maxTokens);
      tier = r.tier;
      tokens = r.tokens;
      const problem = judge(r.text);
      if (problem) {
        outcome = "rejected";
        note = `model reply rejected: ${problem}`;
      } else {
        text = r.text;
        note = `model: ${r.tier}`;
      }
    } catch (e) {
      outcome = "failed";
      note = e instanceof Error && e.name !== "TimeoutError" ? e.message : "the model did not answer in time";
    }
    await this.pool.query("insert into model_calls (purpose, ms, tier, tokens, outcome) values ($1,$2,$3,$4,$5)", [purpose, Date.now() - start, tier, tokens, outcome]);
    return { text, note };
  }

  /** The workflow: mask, read, find plan text, check, draft. It stops before approval. */
  private async run(space: string, participant: string, message: string, useModel: boolean): Promise<{ masked: string; result: Result }> {
    const p = PARTICIPANTS.find((x) => x.id === participant);
    if (!p) throw new Refused("No such participant.", 404);
    const steps: Step[] = [];
    let t = Date.now();
    const step = (agent: string, detail: string) => {
      steps.push({ agent, detail, ms: Date.now() - t });
      t = Date.now();
    };
    const { text, counts } = redact(message);
    const n = Object.values(counts).reduce((a, b) => a + b, 0);
    step("Mask", n ? `Masked ${Object.entries(counts).map(([k, v]) => `${v} ${k}`).join(", ")}` : "No identifiers found");

    const rulesFields = readByRules(text);
    let fields = rulesFields;
    let readBy = "keyword rules";
    let modelNote = "Keyword reading only.";
    let differ: string[] = [];
    if (useModel) {
      const m = await this.model("extract", EXTRACT_SYSTEM, text, space, 90, (raw) => {
        const r = parseModelFields(raw, text);
        return "problem" in r ? r.problem : null;
      });
      modelNote = m.note;
      if (m.text) {
        const r = parseModelFields(m.text, text);
        if ("fields" in r) {
          fields = r.fields;
          readBy = "model";
          differ = disagreements(fields, rulesFields);
        }
      }
    }
    step("Read", `${fields.type.replace("_", " ")} read by ${readBy}. ${modelNote}`);

    const clauses = await this.search(`${fields.type.replace("_", " ")} ${fields.reason ?? ""} ${text}`);
    step("Find plan text", `Sections ${clauses.map((c) => c.id).join(", ")}`);

    const outcome = check(p, fields, text);
    if (differ.length) {
      outcome.checks.push({ clause: "11.5", label: "Two readings agree", result: "review", detail: `Model and keyword rules differ on ${differ.join(", ")}` });
      if (outcome.route === "Ready to approve" || outcome.route === "Needs information") outcome.route = "Compliance review";
    }
    step("Check rules", `${outcome.checks.length} checks, route: ${outcome.route}`);
    const reply = draftReply(p, outcome);
    step("Draft reply", "Written from the check results; not sent");
    return { masked: text, result: { ...outcome, fields, readBy, rulesFields, modelNote, clauses, steps, reply, masked: counts } };
  }

  private async log(space: string, role: string, action: string, request: number | null, detail: string): Promise<void> {
    const last = (await this.pool.query("select seq, hash from audit where space=$1 order by seq desc limit 1", [space])).rows[0] ?? { seq: 0, hash: "" };
    const body: AuditBody = { at: new Date().toISOString(), role, action, request, detail };
    await this.pool.query("insert into audit (space, seq, body, prev, hash) values ($1,$2,$3,$4,$5)", [space, last.seq + 1, JSON.stringify(body), last.hash, link(last.hash, body)]);
  }

  private async insert(space: string, role: string, participant: string, message: string, useModel: boolean): Promise<number> {
    const { masked, result } = await this.run(space, participant, message, useModel);
    const { rows } = await this.pool.query("insert into requests (space, participant, message, status, result) values ($1,$2,$3,'Open',$4) returning id", [space, participant, masked, JSON.stringify(result)]);
    await this.log(space, role, "request read and checked", rows[0].id, `${result.route}; read by ${result.readBy}`);
    return rows[0].id;
  }

  private async seed(space: string): Promise<void> {
    const made = await this.pool.query("insert into spaces (space) values ($1) on conflict do nothing", [space]);
    if (!made.rowCount) return;
    await this.pool.query("delete from spaces where space in (select space from spaces order by created desc offset $1)", [MAX_SPACES]);
    for (const s of SEED_REQUESTS) await this.insert(space, "system", s.participant, s.message, false);
  }

  ensure(space: string): Promise<void> {
    return this.serial(space, () => this.seed(space));
  }

  reset(who: Who): Promise<void> {
    this.writer(who);
    return this.serial(who.space, async () => {
      await this.pool.query("delete from spaces where space=$1", [who.space]);
      await this.seed(who.space);
    });
  }

  private writer(who: Who): void {
    if (who.role === "auditor") throw new Refused("The auditor role can read but not change anything.", 403);
  }

  submit(who: Who, participant: string, message: string): Promise<number> {
    this.writer(who);
    return this.serial(who.space, async () => {
      await this.seed(who.space);
      const n = (await this.pool.query("select count(*)::int as n from requests where space=$1", [who.space])).rows[0].n;
      if (n >= MAX_REQUESTS) throw new Refused("This queue is full. Press Reset.");
      return this.insert(who.space, who.role, participant, message, true);
    });
  }

  decide(who: Who, id: number, decision: "approve" | "return"): Promise<void> {
    this.writer(who);
    return this.serial(who.space, async () => {
      const row = (await this.pool.query("select status, result from requests where space=$1 and id=$2", [who.space, id])).rows[0];
      if (!row) throw new Refused("No such request.", 404);
      if (row.status !== "Open") throw new Refused(`Already ${row.status.toLowerCase()}.`);
      const route: Route = row.result.route;
      if (decision === "approve") {
        const open = (row.result as Result).checks.some((c) => c.result === "fail" || c.result === "missing");
        const deny =
          open
            ? "Cannot approve: a check failed or information is missing. Return it to the participant."
            : route === "Compliance review" && who.role !== "compliance"
              ? "Only the compliance role can approve this one."
              : null;
        if (deny) {
          await this.log(who.space, who.role, "approval refused", id, deny);
          throw new Refused(deny, open ? 409 : 403);
        }
      }
      const status = decision === "approve" ? "Approved" : "Returned";
      await this.pool.query("update requests set status=$3 where space=$1 and id=$2", [who.space, id, status]);
      await this.log(who.space, who.role, status.toLowerCase(), id, route);
    });
  }

  async requests(who: Who): Promise<RequestRow[]> {
    await this.ensure(who.space);
    const { rows } = await this.pool.query("select id, participant, message, status, result from requests where space=$1 order by id desc", [who.space]);
    return rows.map((r) => {
      const name = PARTICIPANTS.find((p) => p.id === r.participant)!.name;
      const hide = who.role === "auditor";
      const result: Result = hide ? { ...r.result, reply: "Hidden from the auditor role." } : r.result;
      return { id: r.id, participant: r.participant, name: hide ? "Name hidden" : name, message: hide ? "Hidden from the auditor role." : r.message, status: r.status, route: r.result.route, result };
    });
  }

  async audit(space: string): Promise<AuditRow[]> {
    await this.ensure(space);
    return (await this.pool.query("select seq, body, prev, hash from audit where space=$1 order by seq", [space])).rows;
  }

  async monitor(): Promise<{ purpose: string; calls: number; used: number; rejected: number; failed: number; p50: number; p95: number; tokens: number | null }[]> {
    const { rows } = await this.pool.query(
      `select purpose, count(*)::int as calls, count(*) filter (where outcome='used')::int as used, count(*) filter (where outcome='rejected')::int as rejected,
       count(*) filter (where outcome='failed')::int as failed, percentile_cont(0.5) within group (order by ms)::int as p50,
       percentile_cont(0.95) within group (order by ms)::int as p95, sum(tokens)::int as tokens from model_calls group by purpose order by purpose`,
    );
    return rows;
  }
}
