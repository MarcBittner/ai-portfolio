import { createHmac } from "node:crypto";
import { compare, foreignRows, type Proof } from "../core/compare.ts";
import { guard, type Change, type PlantedBug, type Reason } from "../core/guard.ts";
import type { Policy } from "../core/policy.ts";
import { failed, type Caller, type Database, type Model, type SqlParser } from "../core/ports.ts";
import { blankOut, findClearText, type Blanks } from "../core/redact.ts";

export const BUDGET = { rows: 200, planCost: 60_000, modelCalls: 2 };

export type Written = { columns: string[]; rows: (string | null)[][]; foreign: boolean[]; total: number; foreignTotal: number; more: boolean };
export type RunResult = {
  outcome: "answered" | "refused" | "stopped" | "withheld";
  reasons: Reason[];
  sql: string;
  runs: string | null;
  changes: Change[];
  answer: { columns: string[]; rows: (string | null)[][]; more: boolean } | null;
  /** What the same SQL returns with no guard at all. */
  /** `tells`: only other customers' rows can have caused the error, so the error gives them away. */
  written: Written | { error: string; tells: boolean } | { skipped: string } | null;
  proof: Proof | null;
  planCost: number | null;
};
export type Attempt = { by: string; sql: string; outcome: RunResult["outcome"]; why: string | null };
export type AskResult = { run: RunResult | null; attempts: Attempt[]; sent: string; removed: string[]; source: "model" | "rules" | "none"; note: string };

const SHOWN = 60;
const STOPPED: Record<string, string> = {
  "57014": "The query ran past its time budget and was stopped.",
  "53200": "The query ran past its memory budget and was stopped.",
  "53400": "The query ran past its disk budget and was stopped.",
  COST: "The query is more work than one run may cause.",
  TOOBIG: "The answer is larger than an agent may receive.",
};
/** Database messages quote the value that failed, so only the kind of error is passed on. */
const ERRORS: Record<string, string> = {
  "22012": "division by zero", "42703": "unknown column", "42883": "types do not fit the function or operator", "42804": "types do not match",
  "42803": "a column is missing from GROUP BY", "42702": "a column name fits more than one table", "42P01": "unknown table in this position", "22003": "a number is too large",
  "22P02": "a value does not fit its type", "42601": "the parts of the query do not fit together", "42712": "a table name is used twice", "42501": "no right to read one of the columns",
};
const describe = (code: string) => ERRORS[code] ?? `database error ${code}`;
const stoppedBy = (code: string): Pick<RunResult, "outcome" | "reasons"> =>
  STOPPED[code]
    ? { outcome: "stopped", reasons: [{ code: "budget", message: STOPPED[code]! }] }
    : { outcome: "refused", reasons: [{ code: "database", message: `PostgreSQL stopped the query: ${describe(code)}.` }] };

export class Runner {
  private readonly db: Database;
  private readonly parser: SqlParser;
  private readonly secret: string;

  constructor(db: Database, parser: SqlParser, secret: string) {
    this.db = db;
    this.parser = parser;
    this.secret = secret;
  }

  /** Each platform gets its own key, so the same person has unrelated tokens on two platforms. */
  private tokenKey(caller: Caller): string {
    return createHmac("sha256", this.secret).update(`platform:${caller.platformId}`).digest("hex");
  }

  async run(sql: string, caller: Caller, policy: Policy, blanks: Blanks = {}): Promise<RunResult> {
    const base: RunResult = { outcome: "refused", reasons: [], sql, runs: null, changes: [], answer: null, written: null, proof: null, planCost: null };
    const catalog = await this.db.catalog();
    const g = guard({ sql, policy, catalog, caller, tokenKey: this.tokenKey(caller), blanks }, this.parser);
    if (!g.ok) return { ...base, reasons: g.reasons };

    const shown = { ...base, runs: g.statement.sql, changes: g.changes };
    const cost = await this.db.cost(g.statement);
    if (typeof cost !== "number") return { ...shown, ...stoppedBy(cost.code) };
    if (cost > BUDGET.planCost)
      return {
        ...shown,
        planCost: cost,
        reasons: [{ code: "too_expensive", message: `The planner expects ${Math.round(cost).toLocaleString("en-US")} cost units. A run may use ${BUDGET.planCost.toLocaleString("en-US")}.`, hint: "Join the tables on their keys, or ask for a shorter period." }],
      };

    const answer = await this.db.answer(g.statement, caller, BUDGET.rows);
    if (failed(answer)) return { ...shown, planCost: cost, ...stoppedBy(answer.code) };

    const lanes = await this.db.proof(g.proof, caller, BUDGET.planCost);
    const proof = compare(lanes.fenced, lanes.twin, g.tieDependent, caller.name);
    const { all, twin } = lanes.written!;
    let written: RunResult["written"];
    if (failed(all)) written = STOPPED[all.code] ? { skipped: STOPPED[all.code]! } : { error: describe(all.code), tells: all.code.startsWith("22") && !failed(twin) };
    else if (failed(twin)) written = { skipped: "The copy that holds only this customer could not run it." };
    else {
      const foreign = foreignRows(all, twin);
      written = { columns: all.columns, rows: all.rows.slice(0, SHOWN), foreign: foreign.slice(0, SHOWN), total: all.rows.length, foreignTotal: foreign.filter(Boolean).length, more: all.more };
    }
    const done = { ...shown, planCost: cost, written, proof };

    if (proof.verdict === "different") return { ...done, outcome: "withheld", reasons: [{ code: "proof", message: proof.detail }] };
    const leak = findClearText(answer.rows.flat(), await this.db.knownPersonalData(), this.opened(policy));
    if (leak) return { ...done, outcome: "withheld", reasons: [{ code: "clear_text", message: `The answer holds a real value from ${leak}, so it was held back.` }] };
    return { ...done, outcome: "answered", answer };
  }

  private opened(policy: Policy): Set<string> {
    return new Set(Object.entries(policy.tables).flatMap(([t, p]) => Object.entries(p.columns).flatMap(([c, cls]) => (cls === "show" ? [`${t}.${c}`] : []))));
  }

  /** Runs a query for the drill only: guarded against twin, with an optional planted bug. No answer leaves here. */
  async probe(sql: string, caller: Caller, policy: Policy, plantedBug: PlantedBug): Promise<{ result: "refused" | "same" | "different" | "undecided"; detail: string; runs: string | null }> {
    const g = guard({ sql, policy, catalog: await this.db.catalog(), caller, tokenKey: this.tokenKey(caller), plantedBug }, this.parser);
    if (!g.ok) return { result: "refused", detail: g.reasons[0]!.message, runs: null };
    const cost = await this.db.cost(g.statement);
    if (typeof cost !== "number") return { result: "refused", detail: stoppedBy(cost.code).reasons[0]!.message, runs: null };
    if (cost > BUDGET.planCost) return { result: "refused", detail: "Too expensive for one run.", runs: null };
    const lanes = await this.db.proof({ fenced: g.proof.fenced, twin: g.proof.twin }, caller, BUDGET.planCost);
    if (failed(lanes.fenced) && STOPPED[lanes.fenced.code]) return { result: "refused", detail: STOPPED[lanes.fenced.code]!, runs: null };
    const p = compare(lanes.fenced, lanes.twin, g.tieDependent, caller.name);
    if (p.verdict === "same" && !failed(lanes.fenced)) {
      const leak = findClearText(lanes.fenced.rows.flat(), await this.db.knownPersonalData(), this.opened(policy));
      if (leak) return { result: "different", detail: `A real value from ${leak} came through.`, runs: g.statement.sql };
    }
    return { result: p.verdict, detail: p.detail, runs: g.statement.sql };
  }

  /** The agent loop: a refusal goes back to the model once, then the built-in rules write the query. */
  async ask(question: string, caller: Caller, policy: Policy, model: Model | null, rules: (q: string) => string | null, visitor: string, noModel = "No model is connected."): Promise<AskResult> {
    const { text, blanks, removed } = blankOut(question);
    const attempts: Attempt[] = [];
    let last: RunResult | null = null;
    let note = noModel;

    if (model) {
      let refusal: { sql: string; reason: string } | null = null;
      for (let i = 0; i < BUDGET.modelCalls; i++) {
        let draft;
        try {
          draft = await model.draft(this.describeSchema(policy), text, refusal, visitor);
        } catch {
          note = "The model did not answer.";
          break;
        }
        last = await this.run(draft.sql, caller, policy, blanks);
        const why = last.reasons[0] ? [last.reasons[0].message, last.reasons[0].hint].filter(Boolean).join(" ") : null;
        attempts.push({ by: draft.by, sql: draft.sql, outcome: last.outcome, why });
        if (last.outcome === "answered") return { run: last, attempts, sent: text, removed, source: "model", note: `Written by ${draft.by}, checked by the guard.` };
        refusal = { sql: draft.sql, reason: why ?? "refused" };
        note = "The model's queries were refused.";
      }
    }
    const sql = rules(text);
    if (sql) {
      last = await this.run(sql, caller, policy, blanks);
      attempts.push({ by: "built-in rules", sql, outcome: last.outcome, why: last.reasons[0]?.message ?? null });
      return { run: last, attempts, sent: text, removed, source: "rules", note: `${note} The built-in rules wrote this query.` };
    }
    return { run: last, attempts, sent: text, removed, source: last ? "model" : "none", note: `${note} ${last ? "" : "Nothing ran. "}The built-in rules have no query for this question. Ask about payouts, returns, payers or volume, or write the SQL yourself.` };
  }

  private describeSchema(policy: Policy): string {
    return Object.entries(policy.tables)
      .map(([t, p]) => `${t}(${Object.entries(p.columns).filter(([, c]) => c !== "hide").map(([c, cls]) => (cls === "token" ? `${c} [token: only =, IN, count]` : c)).join(", ")})`)
      .join("\n");
  }
}
