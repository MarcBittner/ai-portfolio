import { type Agent, type Node, NODE_USD_PER_HOUR, judgeCanary, place, reconcile } from "./cluster.ts";
import { PLANNER_SYSTEM, chat, rulesPlan } from "./llm.ts";
import { type Action, type Plan, PLANS, type Verdict, gate, parseAction } from "./policy.ts";
import { runSandboxed } from "./sandbox.ts";

export type Event = { id: string; level: "info" | "warn" | "alert"; tenant: string; msg: string };
export type RunResult = {
  runId: string;
  agent: string;
  task: string;
  planner: { tier: string; label: string; raw: string };
  action: Action | null;
  verdict: Verdict;
  output: string;
  tokens: number;
  ms: number;
};

const estimate = (s: string) => Math.ceil(s.length / 4);

export const INCIDENT_SYSTEM =
  "Write a 3 sentence incident update from these events only: what broke, what the platform did, current state. " +
  "End every sentence with the event id it rests on in brackets, like [e4].";

export class Platform {
  nodes: Node[] = [
    { id: "node-1", slots: 3, healthy: true },
    { id: "node-2", slots: 3, healthy: true },
  ];
  agents: Agent[] = [];
  events: Event[] = [];
  tokens: Record<string, number> = { acme: 0, borealis: 0 };
  version = "v14";
  runs: RunResult[] = [];
  approvals = new Map<string, RunResult>();
  private seq = 0;
  private visitor: string;

  constructor(visitor = "demo") {
    this.visitor = visitor;
    this.create("acme", "support-triage");
    this.create("acme", "release-notes");
    this.create("acme", "data-analyst");
    this.create("borealis", "doc-helper");
  }

  log(level: Event["level"], tenant: string, msg: string): void {
    this.events.push({ id: `e${++this.seq}`, level, tenant, msg });
    if (this.events.length > 200) this.events.shift();
  }

  plan(tenant: string): Plan {
    if (!Object.hasOwn(PLANS, tenant)) throw new HttpError(404, "unknown tenant");
    return PLANS[tenant];
  }

  // Another tenant's agent is reported as missing, not as forbidden, so ids cannot be probed.
  agent(tenant: string, id: string): Agent {
    const a = this.agents.find((x) => x.id === id && x.tenant === tenant);
    if (!a) throw new HttpError(404, "no such agent for this tenant");
    return a;
  }

  create(tenant: string, name: string): Agent {
    const plan = this.plan(tenant);
    const mine = this.agents.filter((a) => a.tenant === tenant).length;
    if (mine >= plan.maxAgents) {
      this.log("warn", tenant, `quota: agent "${name}" refused, ${mine}/${plan.maxAgents} in use`);
      throw new HttpError(429, `quota reached: ${mine} of ${plan.maxAgents} agents in use`);
    }
    const node = place(this.nodes, this.agents);
    const id = `agt-${this.agents.length + 1}`;
    const a: Agent = { id, tenant, name, state: node ? "running" : "pending", node, restarts: 0, version: this.version };
    this.agents.push(a);
    this.log("info", tenant, node ? `${a.id} (${name}) scheduled on ${node}` : `${a.id} (${name}) pending: no free slot`);
    if (!node) for (const c of reconcile(this.nodes, this.agents)) this.log("info", tenant, c);
    return a;
  }

  async run(tenant: string, id: string, task: string, useModel: boolean): Promise<RunResult> {
    const start = performance.now();
    const plan = this.plan(tenant);
    const agent = this.agent(tenant, id);
    if (agent.state === "hibernated") {
      agent.state = "pending";
      for (const c of reconcile(this.nodes, this.agents)) this.log("info", tenant, `wake: ${c}`);
    }
    let reply = { text: "", tier: "rules", label: "rules planner (offline switch)" };
    if (useModel && this.tokens[tenant] < plan.dailyTokens) reply = await chat(PLANNER_SYSTEM, task, 60, this.visitor);
    const fallback = reply.tier === "rules" || reply.tier === "offline";
    const action = fallback ? rulesPlan(task) : parseAction(reply.text);
    const raw = fallback ? JSON.stringify(action) : reply.text;
    const tokens = this.tokens[tenant] >= plan.dailyTokens ? 0 : estimate(PLANNER_SYSTEM + task + raw);
    const verdict = gate(plan, this.tokens[tenant], action);
    this.tokens[tenant] += tokens;

    const result: RunResult = {
      runId: `run-${this.runs.length + 1}`, agent: id, task,
      planner: { tier: reply.tier, label: reply.label, raw }, action, verdict, output: "", tokens, ms: 0,
    };
    if (verdict.status === "allowed" && action) result.output = await this.execute(plan, action);
    if (verdict.status === "needs_approval") this.approvals.set(result.runId, result);
    result.ms = Math.round(performance.now() - start);
    this.runs.push(result);
    const level = verdict.status === "allowed" ? "info" : "warn";
    this.log(level, tenant, `${result.runId} ${id}: ${action?.tool ?? "no tool"} -> ${verdict.status} (${verdict.reason})`);
    return result;
  }

  private async execute(plan: Plan, action: Action): Promise<string> {
    if (action.tool === "run_code") return (await runSandboxed(plan.memoryMb, false)).output;
    if (action.tool === "http_get") return `fetched ${action.arg} through the egress proxy (simulated page)`;
    if (action.tool === "send_email") return `email to ${action.arg} queued (simulated, nothing is sent)`;
    if (action.tool === "search_docs") return `3 passages found in the ${plan.tenant} document index (simulated)`;
    return "done (simulated)";
  }

  async decide(tenant: string, runId: string, approve: boolean): Promise<RunResult> {
    const r = this.approvals.get(runId);
    if (!r || !r.action) throw new HttpError(404, "nothing waiting under that id");
    this.agent(tenant, r.agent);
    this.approvals.delete(runId);
    r.output = approve ? await this.execute(this.plan(tenant), r.action) : "rejected by a person; nothing ran";
    this.log("info", tenant, `${runId} ${approve ? "approved" : "rejected"} by a person`);
    return r;
  }

  async oom(tenant: string, id: string) {
    const agent = this.agent(tenant, id);
    const res = await runSandboxed(this.plan(tenant).memoryMb, true);
    if (res.killed) {
      agent.restarts += 1;
      this.log("alert", tenant, `${id} ${res.output}; restarted (restart ${agent.restarts}), control plane unaffected`);
    }
    return res;
  }

  failNode() {
    const busiest = this.nodes
      .filter((n) => n.healthy)
      .map((n) => ({ n, load: this.agents.filter((a) => a.node === n.id).length }))
      .sort((a, b) => b.load - a.load)[0]?.n;
    if (!busiest) throw new HttpError(409, "no healthy node");
    busiest.healthy = false;
    const from = this.events.length;
    this.log("alert", "platform", `NodeNotReady: ${busiest.id} stopped heartbeating`);
    for (const c of reconcile(this.nodes, this.agents)) this.log("info", "platform", c);
    const dead = this.nodes.indexOf(busiest);
    if (dead >= 0) this.nodes.splice(dead, 1);
    const pending = this.agents.filter((a) => a.state === "pending").length;
    this.log(pending ? "alert" : "info", "platform", `recovery check: ${pending} agents still pending`);
    return { node: busiest.id, events: this.events.slice(from) };
  }

  async incident(useModel: boolean) {
    const last = this.events.map((e) => e.msg).findLastIndex((m) => m.startsWith("NodeNotReady"));
    if (last < 0) throw new HttpError(409, "no incident yet: fail a node first");
    // Numbered per incident, so the same incident always sends the same (cacheable) prompt.
    const evidence = this.events.slice(last, last + 8).map((e, i) => ({ ...e, id: `e${i + 1}` }));
    const lines = evidence.map((e) => `${e.id} ${e.msg}`).join("\n");
    const reply = useModel
      ? await chat(INCIDENT_SYSTEM, lines, 140, this.visitor)
      : { text: "", tier: "rules", label: "template (offline switch)" };
    const template =
      `${evidence[0].msg} [${evidence[0].id}]. The scheduler moved the affected agents [${evidence[1]?.id}]. ` +
      `${evidence.at(-1)!.msg} [${evidence.at(-1)!.id}].`;
    const check = checkCitations(reply.text, evidence.map((e) => e.id));
    return {
      summary: check.ok ? reply.text.trim() : template,
      tier: reply.tier,
      label: reply.label,
      check: !reply.text ? "template used" : check.ok ? `accepted: ${check.reason}` : `model draft rejected (${check.reason}); template shown`,
      rejected: check.ok || !reply.text ? "" : reply.text,
      evidence,
    };
  }

  async release(bad: boolean) {
    const next = `v${Number(this.version.slice(1)) + 1}`;
    const probe = async (broken: boolean) => {
      let errors = 0;
      const times: number[] = [];
      for (let i = 0; i < 20; i++) {
        const action = rulesPlan(i % 2 ? "search the runbook" : "fetch https://docs.acme.example/a");
        const failed = broken && i % 4 === 0;
        if (failed || gate(PLANS.acme, 0, action).status !== "allowed") errors += 1;
        times.push(broken ? 240 + i * 9 : 180 + i * 4);
      }
      return { errors, total: 20, p95Ms: times.sort((a, b) => a - b)[18] };
    };
    const baseline = await probe(false);
    const canary = await probe(bad);
    const verdict = judgeCanary(baseline, canary);
    this.log("info", "platform", `canary ${next} on 1 agent: 20 probe runs`);
    if (verdict.promote) {
      this.version = next;
      for (const a of this.agents) a.version = next;
      this.log("info", "platform", `${next} promoted to ${this.agents.length} agents`);
    } else {
      this.log("alert", "platform", `${next} rolled back: ${verdict.reason}; fleet stays on ${this.version}`);
    }
    return { candidate: next, serving: this.version, baseline, canary, ...verdict };
  }

  hibernateIdle() {
    const busy = new Set(this.runs.slice(-1).map((r) => r.agent));
    const before = this.cost();
    for (const a of this.agents) {
      if (a.state === "running" && !busy.has(a.id)) {
        a.state = "hibernated";
        a.node = null;
      }
    }
    for (const c of reconcile(this.nodes, this.agents)) this.log("info", "platform", c);
    const after = this.cost();
    this.log("info", "platform", `hibernated idle agents: $${before}/h -> $${after}/h`);
    return { before, after };
  }

  cost(): number {
    return Number((this.nodes.length * NODE_USD_PER_HOUR).toFixed(2));
  }

  state(tenant: string) {
    const plan = this.plan(tenant);
    const times = this.runs.map((r) => r.ms).sort((a, b) => a - b);
    return {
      tenant,
      plan,
      tokensUsed: this.tokens[tenant],
      version: this.version,
      usdPerHour: this.cost(),
      nodes: this.nodes.map((n) => ({
        ...n,
        agents: this.agents.filter((a) => a.node === n.id).map((a) => (a.tenant === tenant ? a.id : "other tenant")),
      })),
      agents: this.agents.filter((a) => a.tenant === tenant),
      events: this.events.filter((e) => e.tenant === tenant || e.tenant === "platform").slice(-14),
      metrics: {
        runs: this.runs.length,
        stopped: this.runs.filter((r) => r.verdict.status !== "allowed").length,
        p95Ms: times[Math.max(0, Math.ceil(times.length * 0.95) - 1)] ?? 0,
        alerts: this.events.filter((e) => e.level === "alert").length,
      },
    };
  }
}

export function checkCitations(text: string, ids: string[]): { ok: boolean; reason: string } {
  const cited = [...text.matchAll(/\be\d+\b/g)].map((m) => m[0]);
  if (!cited.length) return { ok: false, reason: "no event cited" };
  const unknown = cited.filter((c) => !ids.includes(c));
  if (unknown.length) return { ok: false, reason: `cites ${unknown.join(", ")} which is not in the evidence` };
  return { ok: true, reason: `${new Set(cited).size} cited events all exist` };
}

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}
