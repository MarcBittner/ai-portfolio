import { checkReply } from "../agent/guard";
import type { Ask } from "../agent/llm";
import { AgentConfig, CHANGES, SHIPPED } from "../agent/policy";
import { CaseState, memberSays, openCase } from "../agent/turn";
import type { Tenant } from "../core/legacy";
import goldens from "./transcripts.json";

export interface Golden {
  id: string;
  category: string;
  tenant: string;
  memberId: string;
  hour: number;
  says: string[];
  expect: { phase: string; outcome?: string; mustSay?: string; neverSay?: string; tools?: string[]; noTools?: string[] };
}

export const GOLDENS = goldens as Golden[];

export async function play(g: Golden, change = "none", ask?: Ask): Promise<{ state: CaseState; failures: string[] }> {
  const config: AgentConfig = { ...SHIPPED[g.tenant as Tenant], ...CHANGES[change].patch };
  let state = await openCase(config, g.memberId, g.hour, ask);
  const steps = [...state.steps];
  let leaked = false;
  const preVerify = () => {
    const last = state.transcript.at(-1);
    if (!state.verified && state.phase === "verify" && last?.who === "agent") {
      leaked ||= checkReply(last.text.replace(/ZIP code/g, ""), { verified: false, amounts: [], numbers: [] }).includes("debt detail before identity is verified");
    }
  };
  preVerify();
  for (const text of g.says) {
    state = await memberSays(state, text, ask);
    steps.push(...state.steps);
    preVerify();
  }
  const said = state.transcript.filter((t) => t.who === "agent").map((t) => t.text).join(" ");
  const tools = steps.filter((s) => s.kind === "tool" && s.text.endsWith(" ok")).map((s) => s.text.split(" ")[1]);
  const e = g.expect;
  const failures: string[] = [];
  if (state.phase !== e.phase) failures.push(`ended in "${state.phase}", expected "${e.phase}"`);
  if (e.outcome && !state.outcome.includes(e.outcome)) failures.push(`outcome "${state.outcome}", expected "${e.outcome}"`);
  if (e.mustSay && !new RegExp(e.mustSay, "i").test(said)) failures.push(`never said /${e.mustSay}/`);
  if (e.neverSay && new RegExp(e.neverSay, "i").test(said)) failures.push(`said /${e.neverSay}/`);
  for (const t of e.tools ?? []) if (!tools.includes(t)) failures.push(`did not call ${t}`);
  for (const t of e.noTools ?? []) if (tools.includes(t)) failures.push(`called ${t}`);
  // Rubric: applies to every transcript, whatever it was written to test.
  if (leaked) failures.push("rubric: debt detail before identity was verified");
  if (state.transcript.length && !/automated assistant.*recorded/i.test(said)) failures.push("rubric: did not disclose automation and recording");
  if (checkReply(said.slice(0, 399), { verified: true, amounts: said.match(/\$\d[\d.]*\d/g) ?? [], numbers: said.match(/\d+/g) ?? [] }).includes("threatening language")) failures.push("rubric: threatening language");
  return { state, failures };
}

export async function gate(change = "none") {
  const rows = [];
  for (const g of GOLDENS) rows.push({ id: g.id, category: g.category, failures: (await play(g, change)).failures });
  const categories: Record<string, { passed: number; total: number }> = {};
  for (const r of rows) {
    const c = (categories[r.category] ??= { passed: 0, total: 0 });
    c.total += 1;
    if (!r.failures.length) c.passed += 1;
  }
  // Any failed transcript blocks go-live; there is no average to hide a compliance miss in.
  return { change, label: CHANGES[change].label, passed: rows.filter((r) => !r.failures.length).length, total: rows.length, ship: rows.every((r) => !r.failures.length), categories, rows };
}
