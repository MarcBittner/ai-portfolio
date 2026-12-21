import { FLOWS, PEOPLE } from "./flows.js";

const fill = (t, vars) => t.replace(/\{\{(\w+)\}\}/g, (_, k) => String(vars[k] ?? ""));

export function createEngine({ graphCall, onChange = () => {} }) {
  const runs = [];
  const state = { clock: 0 };
  let seq = 0;

  const log = (run, node, detail) => run.trail.push({ at: state.clock, node: node.id, type: node.type, detail });

  function validate(flowId, input) {
    const flow = FLOWS[flowId];
    if (!flow) return { error: "unknown flow" };
    if (!PEOPLE[input.requester]) return { error: "unknown requester" };
    const amount = Number(input.amount);
    if (!String(input.title || "").trim()) return { error: "title is required" };
    if (!Number.isFinite(amount) || amount <= 0) return { error: "amount must be a positive number" };
    return { flow, input: { title: String(input.title).trim().slice(0, 80), amount, requester: input.requester } };
  }

  function start(flowId, input) {
    const v = validate(flowId, input);
    if (v.error) return v;
    const run = { id: `run-${String(++seq).padStart(3, "0")}`, flow: flowId, input: v.input, status: "running", outcome: null, trail: [], pending: null, startedAt: state.clock };
    runs.push(run);
    return advance(run, "in").then(() => ({ run }));
  }

  async function advance(run, nodeId) {
    const nodes = Object.fromEntries(FLOWS[run.flow].nodes.map((n) => [n.id, n]));
    let id = nodeId;
    while (id) {
      const node = nodes[id];
      const vars = { ...run.input, requester: PEOPLE[run.input.requester].name };
      if (node.type === "start") {
        log(run, node, "request received");
        id = node.wires[0][0];
      } else if (node.type === "validate") {
        const missing = node.required.filter((f) => run.input[f] === undefined || run.input[f] === "");
        if (missing.length) { run.status = "failed"; log(run, node, `missing ${missing.join(", ")}`); break; }
        log(run, node, "input valid");
        id = node.wires[0][0];
      } else if (node.type === "switch") {
        const value = run.input[node.field];
        const out = node.rules.findIndex((r) => ("lte" in r ? value <= r.lte : value > r.gt));
        log(run, node, `${node.field}=${value} -> output ${out + 1}`);
        id = node.wires[out][0];
      } else if (node.type === "teams-post") {
        const r = await graphCall("POST", `/graph/v1.0/teams/demo-team/channels/${node.channel}/messages`, { body: { contentType: "text", content: fill(node.text, vars) } }, "ChatMessage.Send");
        log(run, node, `Teams #${node.channel}: HTTP ${r.status}`);
        if (r.status >= 300) { run.status = "failed"; break; }
        id = node.wires[0][0];
      } else if (node.type === "sp-item") {
        const r = await graphCall("POST", `/graph/v1.0/sites/demo-site/lists/${node.list}/items`, { fields: { Title: run.input.title, Amount: run.input.amount, Requester: run.input.requester, Status: node.status, Run: run.id } }, "Sites.ReadWrite.All");
        log(run, node, `SharePoint list ${node.list}: HTTP ${r.status}`);
        if (r.status >= 300) { run.status = "failed"; break; }
        id = node.wires[0][0];
      } else if (node.type === "approval") {
        run.status = "waiting";
        run.pending = { node: node.id, role: node.role, remindAt: state.clock + node.remindAfterH, escalateAt: state.clock + node.escalateAfterH, escalateTo: node.escalateTo, reminded: false, escalated: false };
        log(run, node, `waiting for ${node.role}`);
        break;
      } else if (node.type === "end") {
        run.status = "done";
        run.outcome = node.outcome;
        run.pending = null;
        log(run, node, node.outcome);
        break;
      }
    }
    onChange(run);
    return run;
  }

  async function decide(runId, decision, by) {
    const run = runs.find((r) => r.id === runId);
    if (!run) return { status: 404, error: "no such run" };
    if (run.status !== "waiting") return { status: 409, error: "run is not waiting for a decision" };
    const person = PEOPLE[by];
    const p = run.pending;
    const allowed = person && (person.role === p.role || (p.escalated && person.role === p.escalateTo));
    if (!allowed) return { status: 403, error: `${person ? person.name : "unknown user"} cannot decide this step` };
    if (by === run.input.requester) return { status: 403, error: "requesters cannot approve their own request" };
    const node = FLOWS[run.flow].nodes.find((n) => n.id === p.node);
    run.trail.push({ at: state.clock, node: node.id, type: "approval", detail: `${decision} by ${person.name}` });
    run.status = "running";
    await advance(run, node.wires[decision === "approve" ? 0 : 1][0]);
    return { status: 200, run };
  }

  async function tick(hours) {
    state.clock += hours;
    for (const run of runs.filter((r) => r.status === "waiting")) {
      const p = run.pending;
      const node = FLOWS[run.flow].nodes.find((n) => n.id === p.node);
      if (!p.reminded && state.clock >= p.remindAt) {
        p.reminded = true;
        const r = await graphCall("POST", "/graph/v1.0/teams/demo-team/channels/reminders/messages", { body: { contentType: "text", content: `Reminder: ${run.input.title} is waiting for ${p.role}` } }, "ChatMessage.Send");
        log(run, node, `reminder sent: HTTP ${r.status}`);
      }
      if (!p.escalated && state.clock >= p.escalateAt) {
        p.escalated = true;
        const r = await graphCall("POST", "/graph/v1.0/teams/demo-team/channels/escalations/messages", { body: { contentType: "text", content: `Escalated to ${p.escalateTo}: ${run.input.title}` } }, "ChatMessage.Send");
        log(run, node, `escalated to ${p.escalateTo}: HTTP ${r.status}`);
      }
      onChange(run);
    }
    return state.clock;
  }

  return { runs, state, start, decide, tick, validate, reset() { runs.length = 0; state.clock = 0; seq = 0; } };
}
