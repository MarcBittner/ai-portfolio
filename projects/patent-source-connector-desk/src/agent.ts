/** A rule planner stands where a model would pick tools. Every call goes over MCP. */
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { mcpServer } from "./mcp.js";
import { Fault } from "./register.js";
import { card, ids, Stage } from "./tools.js";

export type Rules = "v1" | "v2";
export type Verdict = "could still block" | "cannot block" | "not determined";
export interface Line { text: string; source: string }
export interface Finding { id: string; title: string; verdict: Verdict; owner: string | null; lines: Line[] }
export interface Call { tool: string; arg: string; reply: string }
export interface Answer { summary: string; findings: Finding[]; calls: Call[] }

export async function connect(stage: Stage, fault: Fault) {
  const [a, b] = InMemoryTransport.createLinkedPair();
  const server = mcpServer(stage, fault);
  const client = new Client({ name: "desk-agent", version: "1.0.0" });
  await server.connect(b);
  await client.connect(a);
  return { client, close: async () => { await client.close(); await server.close(); } };
}

export async function ask(question: string, stage: Stage, fault: Fault = "none", rules: Rules = "v2"): Promise<Answer> {
  const { client, close } = await connect(stage, fault);
  const calls: Call[] = [];
  const call = async <T>(tool: string, args: Record<string, string>): Promise<T | null> => {
    const r = await client.callTool({ name: tool, arguments: args });
    const reply = (r.content as { text: string }[])[0].text;
    calls.push({ tool, arg: Object.values(args)[0], reply });
    return r.isError ? null : (JSON.parse(reply) as T);
  };
  try {
    const wantsOwner = /\b(own|owns|owner|holds|holder|assignee)\b/i.test(question);
    let found = ids(question);
    if (!found.length) found = (await call<string[]>("search_patents", { query: question })) ?? [];
    const findings: Finding[] = [];
    for (const id of found.slice(0, 6)) {
      const d = await call<ReturnType<typeof card>>("get_patent", { id });
      if (!d) continue;
      const lines: Line[] = [{ text: `Filed ${d.filed}. The term by date ${d.termOver ? "ended" : "runs to"} ${d.termEnds}.`, source: `corpus ${id}` }];
      let verdict: Verdict = d.termOver ? "cannot block" : "not determined";
      if (!d.termOver) {
        if (stage >= 2) {
          const s = (await call<{ status: string; why: string; date?: string }>("get_legal_status", { id }))!;
          if (s.status === "lapsed") {
            verdict = "cannot block";
            lines.push({ text: `Lapsed for an unpaid fee, ${s.date}.`, source: `register ${id}` });
          } else if (s.status === "in force") {
            verdict = "could still block";
            lines.push({ text: `In force, as of ${s.date}.`, source: `register ${id}` });
          } else {
            lines.push({ text: `Legal status unknown: ${s.why}.`, source: `register ${id}` });
          }
        } else {
          lines.push({ text: "Legal status not checked: no register tool yet.", source: "none" });
        }
        // v1 is the first draft of the rules, kept to show the failure it caused.
        if (rules === "v1" && verdict === "not determined") verdict = "could still block";
      }
      let owner: string | null = null;
      if (wantsOwner) {
        const o = stage >= 3 ? await call<{ owner: string | null; why?: string }>("get_current_owner", { id }) : null;
        if (o?.owner) {
          owner = o.owner;
          lines.push({ text: `Current owner: ${owner}.`, source: `register ${id}` });
        } else if (rules === "v1") {
          owner = d.ownerAtGrant;
          lines.push({ text: `Owner: ${owner}.`, source: `corpus ${id}` });
        } else {
          lines.push({ text: `Owner at grant was ${d.ownerAtGrant}. Current owner not checked${o?.why ? `: ${o.why}` : ""}.`, source: `corpus ${id}` });
        }
      }
      findings.push({ id, title: d.title, verdict, owner, lines });
    }
    const n = (v: Verdict) => findings.filter((f) => f.verdict === v).length;
    const summary = findings.length
      ? `${findings.length} found. ${n("could still block")} could still block, ${n("cannot block")} cannot, ${n("not determined")} not determined.`
      : "Nothing matched. Name a patent such as DM-1002, or words from a title such as pump seal.";
    return { summary, findings, calls };
  } finally {
    await close();
  }
}
