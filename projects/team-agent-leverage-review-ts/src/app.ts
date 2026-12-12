import * as brief from "./brief.js";
import { WEEKS, build } from "./data.js";
import { attacks, verdictEval } from "./evalrun.js";
import * as llm from "./llm.js";
import { measure, teamTotal } from "./measure.js";
import type { Measure } from "./types.js";

export interface Reply {
  status: number;
  body: unknown;
}

export function createApp(gateway: llm.Gateway | null) {
  const d = build();
  const names = new Map(d.people.map((p) => [p.uid, p.name]));
  const measured = new Map<string, Measure>(
    d.people.map((p) => [p.uid, measure(p.uid, d.prs, p.claimed_pct)]),
  );
  let evalCache: ReturnType<typeof verdictEval> | null = null;

  const find = (uid: string) => measured.get(uid) ?? null;
  const notFound: Reply = { status: 404, body: { detail: "unknown engineer" } };

  async function handle(method: string, path: string, json: any, visitor: string): Promise<Reply> {
    if (path === "/health" && method === "GET") {
      return { status: 200, body: { status: "ok", version: "0.1.0", gateway: gateway !== null } };
    }
    if (path === "/api/team" && method === "GET") {
      const rows = [...measured].map(([u, m]) => ({ name: names.get(u)!, ...m }));
      return { status: 200, body: { rows, total: teamTotal(rows), weeks: WEEKS, gateway: gateway !== null } };
    }
    if (path === "/api/eval" && method === "GET") {
      evalCache ??= verdictEval();
      return { status: 200, body: evalCache };
    }
    const m = /^\/api\/engineer\/([a-z]+)(?:\/(brief|attacks))?$/.exec(path);
    if (!m) return { status: 404, body: { detail: "not found" } };
    const [, uid, action] = m;
    const me = find(uid);
    if (!me) return notFound;
    const name = names.get(uid)!;
    const rules = brief.rulesBrief(d.prs, me, name);
    if (!action && method === "GET") {
      return { status: 200, body: { name, measure: me, prs: d.prs.filter((p) => p.uid === uid), brief: rules } };
    }
    if (action === "attacks" && method === "GET") {
      if (me.verdict === "TOO_LITTLE") {
        return { status: 409, body: { detail: "no measurement for this engineer, nothing to check against" } };
      }
      return { status: 200, body: { cases: attacks(d.prs, me, name) } };
    }
    if (action === "brief" && method === "POST") {
      if (me.verdict === "TOO_LITTLE" || !json?.model) {
        return { status: 200, body: { source: "rules", brief: rules, note: "written by code from the numbers" } };
      }
      if (!gateway) {
        return { status: 200, body: { source: "rules", brief: rules, note: "model unavailable (no gateway configured); showing the rules brief" } };
      }
      try {
        const mine = d.prs.filter((p) => p.uid === uid);
        const r = await llm.modelBrief(gateway, name, rules, mine, brief.facts(d.prs, me), me.verdict, visitor);
        if (r.out === null) {
          return {
            status: 200,
            body: { source: "rules", brief: rules, rejected: r.problems, tier: r.tier, label: r.label, note: "the model's wording was rejected by the checks; showing the rules brief" },
          };
        }
        return {
          status: 200,
          body: { source: "model", brief: r.out, tier: r.tier, label: r.label, note: "model wording, every number and PR id verified against the measurement" },
        };
      } catch (e) {
        if (!(e instanceof llm.GatewayUnavailable)) throw e;
        return { status: 200, body: { source: "rules", brief: rules, note: `model unavailable (${e.message}); showing the rules brief` } };
      }
    }
    return { status: 405, body: { detail: "method not allowed" } };
  }
  return { handle };
}
