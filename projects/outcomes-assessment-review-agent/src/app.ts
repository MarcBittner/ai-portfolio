import { check, review } from "./agent.js";
import { OUTCOMES, SECTIONS, build } from "./data.js";
import { attackResults, outcomeEval, THRESHOLD } from "./evalrun.js";
import { GatewayUnavailable, type Gateway } from "./llm.js";
import { SCENARIO } from "./scenario.js";

export interface Reply {
  status: number;
  body: unknown;
}

const MAX_VISITORS = 200;

export function createApp(gateway: Gateway | null) {
  const ds = build();
  const byId = new Map(ds.artifacts.map((a) => [a.id, a]));
  const proposals = new Map(ds.artifacts.map((a) => [a.id, review(a).proposal]));
  const decisions = new Map<string, Map<string, number>>();
  let evalCache: ReturnType<typeof outcomeEval> | null = null;

  const mine = (v: string) => {
    let m = decisions.get(v);
    if (!m) {
      if (decisions.size >= MAX_VISITORS) decisions.delete(decisions.keys().next().value as string);
      m = new Map();
      decisions.set(v, m);
    }
    return m;
  };

  const finalLevel = (id: string, v: string): number | null => {
    const d = decisions.get(v)?.get(id);
    if (d !== undefined) return d;
    const p = proposals.get(id)!;
    return p.route === "auto" ? p.level : null;
  };

  function queue(v: string) {
    return ds.artifacts.map((a) => {
      const p = proposals.get(a.id)!;
      return {
        id: a.id, outcome: a.outcome, section: a.section, route: p.route, level: p.level,
        decided: decisions.get(v)?.get(a.id) ?? null,
      };
    });
  }

  function report(v: string) {
    return OUTCOMES.map((o) => {
      const arts = ds.artifacts.filter((a) => a.outcome === o.id);
      const by = (list: typeof arts) => {
        const levels = list.map((a) => finalLevel(a.id, v));
        const done = levels.filter((l): l is number => l !== null);
        return { n: list.length, pending: levels.length - done.length, proficient_pct: done.length ? Math.round((done.filter((l) => l >= 3).length / done.length) * 100) : null };
      };
      return { outcome: o.id, name: o.name, course: o.course, all: by(arts), sections: SECTIONS.map((s) => ({ section: s, ...by(arts.filter((a) => a.section === s)) })) };
    });
  }

  async function handle(method: string, path: string, json: any, visitor: string): Promise<Reply> {
    if (path === "/health" && method === "GET") return { status: 200, body: { status: "ok", version: "0.1.0", gateway: gateway !== null } };
    if (path === "/api/scenario" && method === "GET") return { status: 200, body: SCENARIO };
    if (path === "/api/queue" && method === "GET") return { status: 200, body: { rows: queue(visitor), outcomes: OUTCOMES.map((o) => ({ id: o.id, name: o.name })) } };
    if (path === "/api/report" && method === "GET") return { status: 200, body: { rows: report(visitor), sections: SECTIONS } };
    if (path === "/api/eval" && method === "GET") {
      evalCache ??= outcomeEval(ds);
      return { status: 200, body: { rows: evalCache, threshold: THRESHOLD, gateway: gateway !== null } };
    }
    const m = /^\/api\/artifact\/(A\d{3})(\/(attacks|decide|reword))?$/.exec(path);
    if (m) {
      const a = byId.get(m[1]);
      if (!a) return { status: 404, body: { detail: "unknown artifact" } };
      const sub = m[3];
      if (!sub && method === "GET") {
        const r = review(a);
        const o = OUTCOMES.find((x) => x.id === a.outcome)!;
        return { status: 200, body: { artifact: a, outcome: { id: o.id, name: o.name, course: o.course, criteria: o.criteria.map((c) => ({ id: c.id, label: c.label })) }, proposal: r.proposal, trace: r.trace, check: check(r.proposal, a), decided: decisions.get(visitor)?.get(a.id) ?? null } };
      }
      if (sub === "attacks" && method === "GET") {
        const other = ds.artifacts.find((x) => x.outcome === a.outcome && x.id !== a.id && x.section !== a.section)!;
        return { status: 200, body: { results: attackResults(a, other) } };
      }
      if (sub === "decide" && method === "POST") {
        const level = Number(json?.level);
        if (!Number.isInteger(level) || level < 1 || level > 4) return { status: 400, body: { detail: "level must be 1 to 4" } };
        mine(visitor).set(a.id, level);
        return { status: 200, body: { decided: level } };
      }
      if (sub === "reword" && method === "POST") {
        if (!gateway) return { status: 200, body: { used: false, reason: "no model gateway is configured; showing the code-written rationale", text: proposals.get(a.id)!.rationale } };
        const p = proposals.get(a.id)!;
        try {
          const g = await gateway.chat(`Reword in one sentence, keeping every number: ${p.rationale}`, visitor);
          const c = check({ ...p, rationale: g.text }, a);
          if (!c.ok) return { status: 200, body: { used: false, reason: `model wording rejected: ${c.problems[0]}`, text: p.rationale } };
          return { status: 200, body: { used: true, tier: g.tier, label: g.label, text: g.text } };
        } catch (e) {
          if (!(e instanceof GatewayUnavailable)) throw e;
          return { status: 200, body: { used: false, reason: e.message, text: p.rationale } };
        }
      }
    }
    return { status: 404, body: { detail: "not found" } };
  }

  return { handle };
}
