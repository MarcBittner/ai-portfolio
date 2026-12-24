import { segments } from "./expr";
import {
  attachedTo, canDecline, carriesOnAfterError, conditionsOf, isApproval, isAsk, kindOf, readsRecords, shortType, texts, toolsOf, waitCanRunOut,
  writesText, type Condition,
} from "./nodes";
import { clearance, fieldLevel, reachOf } from "./rules";
import { trace, triggers } from "./trace";
import type { Brief, FlowNode, Setup, Workflow } from "./types";

export type BreakMode = "timeout-once" | "key-expired";
export interface Reply {
  text: string;
  source: string;
}
export interface RunOptions {
  wf: Workflow;
  setup: Setup;
  brief: Brief;
  /** What the person asked for approval does. */
  answer: "yes" | "no" | "none";
  breakNode?: string;
  breakMode?: BreakMode;
  ask(prompt: string, node: string): Promise<Reply>;
}
export interface Exposure {
  what: string;
  kind: "field" | "client";
  text: string;
}
export interface Step {
  node: string;
  status: "ok" | "failed" | "waiting";
  attempts: number;
  tool?: string;
  sent: string;
  exposed: Exposure[];
  notes: string[];
  source?: string;
}
export interface Sent {
  node: string;
  to: string;
  body: string;
  exposed: Exposure[];
  flags: string[];
}
export interface Run {
  end: "finished" | "stopped" | "waiting";
  endNote: string;
  steps: Step[];
  emails: Sent[];
}

type Json = Record<string, unknown>;
interface Item {
  json: Json;
  from: Record<string, Json>;
}

class StepError extends Error {}

const HIDDEN = ["self", "globalThis", "window", "fetch", "XMLHttpRequest", "WebSocket", "importScripts", "postMessage", "require", "process"];
const MAX_STEPS = 300;
const MAX_REPLIES = 6;

const show = (v: unknown): string =>
  v === undefined || v === null || Number.isNaN(v) ? "" : typeof v === "string" ? v : typeof v === "object" && !Array.isArray(v) ? JSON.stringify(v) : String(v);
const squash = (s: string) => s.toLowerCase().replace(/\s+/g, " ").trim();

function exposures(sent: string, brief: Brief, setup: Setup, limit: number, checkClients: boolean): Exposure[] {
  const text = squash(sent);
  const out: Exposure[] = [];
  for (const [name, value] of Object.entries(brief)) {
    const level = fieldLevel(setup.fields.find((f) => f.name === name), setup.goLive);
    if (level > limit && value.trim().length > 2 && text.includes(squash(value))) out.push({ what: name, kind: "field", text: value });
  }
  if (!checkClients) return out;
  for (const source of setup.sources.filter((s) => s.holds === "all")) {
    const own = squash([...source.rows.filter((r) => r[source.clientColumn] === brief[setup.clientField]).flatMap((r) => Object.values(r)), ...Object.values(brief)].join("\n"));
    for (const row of source.rows) {
      const client = row[source.clientColumn];
      if (client === brief[setup.clientField]) continue;
      // Two common words can turn up in a new draft by chance, so only a client name or a longer line counts.
      const telling = (v: string) => v === client || v.split(/\s+/).length > 2 || v.length > 17;
      const hit = Object.values(row).find((v) => v.length > 5 && telling(v) && text.includes(squash(v)) && !own.includes(squash(v)));
      if (hit) out.push({ what: client, kind: "client", text: hit });
    }
  }
  return out;
}

export function testCondition(c: Condition, left: unknown, right: unknown, caseSensitive: boolean): boolean | null {
  const fold = (v: unknown) => (typeof v === "string" && !caseSensitive ? v.toLowerCase() : v);
  const l = fold(left);
  const r = fold(right);
  const text = show(l);
  const blank = l === undefined || l === null || l === "" || (Array.isArray(l) && !l.length);
  switch (c.operator?.operation) {
    case "equals": return c.operator.type === "number" ? Number(l) === Number(r) : text === show(r);
    case "notEquals": return c.operator.type === "number" ? Number(l) !== Number(r) : text !== show(r);
    case "true": return l === true || l === "true";
    case "false": return l === false || l === "false";
    case "contains": return Array.isArray(l) ? l.includes(r) : text.includes(show(r));
    case "notContains": return Array.isArray(l) ? !l.includes(r) : !text.includes(show(r));
    case "startsWith": return text.startsWith(show(r));
    case "endsWith": return text.endsWith(show(r));
    case "empty": return blank;
    case "notEmpty": return !blank;
    case "exists": return left !== undefined && left !== null;
    case "notExists": return left === undefined || left === null;
    case "gt": return Number(l) > Number(r);
    case "gte": return Number(l) >= Number(r);
    case "lt": return Number(l) < Number(r);
    case "lte": return Number(l) <= Number(r);
    default: return null;
  }
}

export async function dryRun(o: RunOptions): Promise<Run> {
  const { wf, setup, brief } = o;
  const t = trace(wf, setup);
  const done = new Map<string, Item[]>();
  const steps: Step[] = [];
  const emails: Sent[] = [];
  const looped = new Set<string>();
  const waiting = new Map<string, Map<number, Item[]>>();
  let replies = 0;

  const start = triggers(wf)[0];
  const queue: { name: string; index: number; items: Item[] }[] = [{ name: start, index: 0, items: [{ json: {}, from: {} }] }];
  const finish = (end: Run["end"], endNote: string): Run => ({ end, endNote, steps, emails });

  function scope(items: Item[], i: number) {
    const past = (name: string) => {
      const all = done.get(name);
      if (!all) throw new StepError(wf.nodes.some((n) => n.name === name) ? `it reads from "${name}", which has not run on this route` : `it reads from "${name}", which does not exist`);
      return { item: { json: items[i]?.from[name] ?? all[0]?.json }, first: () => all[0], last: () => all[all.length - 1], all: () => all, itemMatching: (n: number) => all[n], isExecuted: true };
    };
    const names: Record<string, unknown> = {
      $json: items[i]?.json ?? {},
      $input: { item: items[i], first: () => items[0], last: () => items[items.length - 1], all: () => items },
      $: past, $items: (name: string) => past(name).all(), items, item: items[i],
      $node: new Proxy({}, { get: (_x, name) => ({ json: past(String(name)).item.json }) }),
      $now: { toISO: () => `${setup.goLive}T09:00:00.000Z`, toString: () => `${setup.goLive}T09:00:00.000Z` },
      $today: `${setup.goLive}T00:00:00.000Z`, $workflow: { name: wf.name }, $execution: { id: "dry-run" }, $env: {}, $vars: {}, $itemIndex: i, $runIndex: 0,
      ...Object.fromEntries(HIDDEN.map((h) => [h, undefined])),
    };
    return names;
  }

  function evaluate(value: string, items: Item[], i: number, notes: string[]): unknown {
    const names = scope(items, i);
    const parts = segments(value).map((s) => {
      const source = value.slice(s.start, s.end);
      if (s.kind === "text") return source;
      try {
        return new Function(...Object.keys(names), `return (${source.replace(/;\s*$/, "")}\n)`)(...Object.values(names));
      } catch (e) {
        if (e instanceof StepError) throw e;
        // n8n swallows these too: the expression becomes a blank and the run carries on.
        notes.push(`Blank in place of {{ ${source.trim().slice(0, 80)} }}`);
        return undefined;
      }
    });
    return parts.length === 1 && value.startsWith("=") ? parts[0] : parts.map(show).join("");
  }

  const passes = (node: FlowNode, group: ReturnType<typeof conditionsOf>, items: Item[], i: number, notes: string[]) => {
    if (!group.list.length) {
      notes.push("The condition of this step cannot be read here, so it counts as met.");
      return true;
    }
    const results = group.list.map((c) => {
      const side = (v: unknown) => (typeof v === "string" ? evaluate(v, items, i, notes) : v);
      const r = testCondition(c, side(c.leftValue), side(c.rightValue), group.caseSensitive);
      if (r === null) notes.push(`The test "${c.operator?.operation}" is not simulated and counts as no`);
      return r ?? false;
    });
    return group.all ? results.every(Boolean) : results.some(Boolean);
  };

  async function code(node: FlowNode, items: Item[], step: Step): Promise<Json[]> {
    const js = node.parameters.jsCode ?? node.parameters.functionCode;
    if (typeof js !== "string") {
      step.notes.push("Python code is not run here. Its input is handed on unchanged.");
      return items.map((i) => i.json);
    }
    const each = node.parameters.mode === "runOnceForEachItem";
    const out: Json[] = [];
    for (let i = 0; i < (each ? items.length : 1); i++) {
      const names = scope(items, i);
      let result: unknown;
      try {
        result = await new Function(...Object.keys(names), `return (async () => {${js}\n})()`)(...Object.values(names));
      } catch (e) {
        throw new StepError(`its code failed: ${e instanceof Error ? e.message : String(e)}`);
      }
      for (const r of Array.isArray(result) ? result : result ? [result] : []) out.push(r && typeof r === "object" && "json" in r ? (r as { json: Json }).json : (r as Json));
    }
    return out;
  }

  async function service(node: FlowNode, items: Item[], i: number, step: Step): Promise<Json[]> {
    const tools = toolsOf(wf, node, setup);
    step.tool = tools.map((x) => x.name).join(", ");
    const settings = [node, ...attachedTo(wf, node.name)].flatMap((n) => texts(n.parameters));
    const parts = settings
      .filter((s) => s.value.startsWith("=") || /^(message|content|text|subject|prompt|body|sendTo|url)$/i.test(s.path[s.path.length - 1]))
      .map((s) => {
        const v = evaluate(s.value, items, i, step.notes);
        let shown = show(v);
        try {
          const body = JSON.parse(shown);
          if (body && typeof body === "object") shown = texts(body).map((x) => x.value).join("\n");
        } catch {
          // plain text
        }
        return { path: s.path, value: shown, raw: s.value };
      });
    if (settings.some((s) => s.value === "autoMapInputData") || (/^(agent|chain)/i.test(shortType(node)) && node.parameters.promptType !== "define")) {
      parts.push({ path: ["input"], value: texts(items[i].json).map((x) => x.value).join("\n"), raw: "" });
    }
    const sent = parts.map((p) => `${p.path[p.path.length - 1].replace(/^\d+$/, "value")}: ${p.value}`).join("\n");
    const reach = reachOf(node, tools, setup, t);
    const limit = Math.min(3, ...tools.map((x) => clearance(x).limit), reach === "other" ? 0 : 3);
    const writes = writesText(wf, node, setup);
    const exposed = exposures(sent, brief, setup, limit, writes || reach !== "inside");
    step.sent = step.sent ? `${step.sent}\n\n${sent}` : sent;
    for (const e of exposed) if (!step.exposed.some((x) => x.what === e.what)) step.exposed.push(e);

    if (o.breakNode === node.name) {
      if (o.breakMode === "key-expired") throw new StepError("the service answered 401, the key has expired");
      if (step.attempts === 1) throw new StepError("the service did not answer in time");
    }

    if (reach !== "inside" && !isAsk(node)) {
      const body = parts.find((p) => /^(message|text|html|content|jsonBody|body)$/i.test(p.path[p.path.length - 1]));
      const flags: string[] = [];
      for (const p of parts) {
        for (const s of segments(p.raw)) {
          if (s.kind !== "code") continue;
          const one = `={{${p.raw.slice(s.start, s.end)}}}`;
          if ([...t.ofText(node.name, one).values()].some((l) => l.kind === "ai") && !show(evaluate(one, items, i, [])).trim()) flags.push("The draft is empty.");
        }
      }
      for (const f of setup.fields) if (sent.includes(`[${f.name}]`)) flags.push(`It still shows the placeholder [${f.name}].`);
      emails.push({
        node: node.name, to: parts.filter((p) => /^(sendTo|toEmail|toRecipients)$/.test(p.path[p.path.length - 1])).map((p) => p.value).join(", ") || tools[0]?.name || "",
        body: body?.value ?? sent, exposed, flags: [...new Set(flags)],
      });
    }

    if (readsRecords(node)) {
      const rows = setup.sources.find((s) => s.node === node.name)?.rows ?? [];
      if (!rows.length) step.notes.push("No sample records are listed for this library, so one empty record is used.");
      return rows.length ? rows.map((r) => ({ ...r })) : [{}];
    }
    if (writes) {
      const prompt = parts.filter((p) => /^(content|text|prompt|input|systemMessage|jsonBody|body|value)$/i.test(p.path[p.path.length - 1])).map((p) => p.value).join("\n") || sent;
      const reply = ++replies > MAX_REPLIES ? { text: "(No further replies are asked for in one dry run.)", source: "not asked" } : await o.ask(prompt, node.name);
      step.source = reply.source;
      const text = reply.text;
      // One answer in the shapes that the common AI services use, so that either way of reading it works.
      return [{
        text, output: /^agent/i.test(shortType(node)) ? text : [{ content: [{ type: "output_text", text }] }], response: text,
        message: { role: "assistant", content: text }, content: [{ type: "text", text }], choices: [{ message: { role: "assistant", content: text } }],
      }];
    }
    return [{ ok: true }];
  }

  /** Runs one step and gives its items by output, or "wait" when nobody answered. */
  async function execute(node: FlowNode, items: Item[], step: Step): Promise<Item[][] | "wait"> {
    const same = [items];
    if (node.disabled) return same;
    const type = shortType(node);
    const kind = kindOf(node);
    const next = (i: number, json: Json): Item => ({ json, from: items[i]?.from ?? {} });

    if (kind === "trigger") {
      const json: Json = type === "formTrigger" ? { ...brief, submittedAt: `${setup.goLive}T09:00:00.000Z`, formMode: "test" } : { ...brief, body: { ...brief }, query: {} };
      return [[{ json, from: {} }]];
    }
    if (isAsk(node)) {
      await service(node, items, 0, step);
      const answer = o.answer === "no" && !canDecline(node) ? "none" : o.answer;
      if (answer === "none") {
        if (!waitCanRunOut(node)) return "wait";
        step.notes.push("Nobody answered. The wait ran out and the run went on without an answer.");
        return same;
      }
      step.notes.push(answer === "yes" ? "The account lead says yes." : "The account lead says no.");
      return [[next(0, { data: isApproval(node) ? { approved: answer === "yes" } : { text: "OK" } })]];
    }
    if (type === "if" || type === "filter") {
      const group = conditionsOf(node);
      const verdict = items.map((_, i) => passes(node, group, items, i, step.notes));
      return [items.filter((_, i) => verdict[i]), type === "if" ? items.filter((_, i) => !verdict[i]) : []];
    }
    if (type === "switch") {
      const rules = (node.parameters.rules as { values?: { conditions?: unknown }[] } | undefined)?.values ?? [];
      const out: Item[][] = [...rules.map(() => []), []];
      items.forEach((item, i) => {
        const hit = rules.findIndex((r) => passes(node, conditionsOf({ ...node, parameters: r as Record<string, unknown> }), items, i, step.notes));
        out[hit < 0 ? rules.length : hit].push(item);
      });
      return out;
    }
    if (type === "splitInBatches") {
      if (looped.has(node.name)) return [items, []];
      looped.add(node.name);
      return [[], items];
    }
    if (type === "limit") return [items.slice(0, Number(node.parameters.maxItems ?? 1))];
    if (type === "splitOut") {
      const field = String(node.parameters.fieldToSplitOut ?? "");
      return [items.flatMap((item, i) => {
        const v = item.json[field];
        return (Array.isArray(v) ? v : [v]).map((x) => next(i, x && typeof x === "object" ? (x as Json) : { [field]: x }));
      })];
    }
    if (type === "aggregate" && node.parameters.aggregate === "aggregateAllItemData") {
      return [[next(0, { [String(node.parameters.destinationFieldName ?? "data")]: items.map((x) => x.json) })]];
    }
    if (type === "set") {
      const list = (node.parameters.assignments as { assignments?: { name: string; value: unknown }[] } | undefined)?.assignments;
      if (Array.isArray(list) && node.parameters.mode !== "raw") {
        return [items.map((item, i) => {
          const json: Json = node.parameters.includeOtherFields === true ? structuredClone(item.json) : {};
          for (const a of list) {
            const path = String(a.name).split(".");
            let at = json;
            for (const p of path.slice(0, -1)) at = (at[p] = typeof at[p] === "object" && at[p] ? at[p] : {}) as Json;
            Object.defineProperty(at, path[path.length - 1], {
              value: typeof a.value === "string" ? evaluate(a.value, items, i, step.notes) : a.value, enumerable: true, writable: true, configurable: true,
            });
          }
          return next(i, json);
        })];
      }
    }
    if (kind === "code") return [(await code(node, items, step)).map((json, i) => next(Math.min(i, items.length - 1), json))];
    if (kind === "service") {
      const out: Item[] = [];
      for (let i = 0; i < items.length; i++) out.push(...(await service(node, items, i, step)).map((json) => next(i, json)));
      return [out];
    }
    if (!["merge", "noOp", "wait", "sort", "removeDuplicates"].includes(type)) step.notes.push("This kind of step is not simulated. Its input is handed on unchanged.");
    return same;
  }

  for (;;) {
    let job = queue.shift();
    if (!job) {
      const late = waiting.entries().next().value;
      if (!late) break;
      waiting.delete(late[0]);
      job = { name: late[0], index: -1, items: [...late[1].values()].flat() };
    }
    const node = t.node(job.name);
    if (job.index >= 0 && shortType(node) === "merge" && !node.disabled) {
      const slots = new Set(Object.values(wf.connections).flatMap((c) => (c.main ?? []).flatMap((s) => (s ?? []).filter((x) => x.node === job.name).map((x) => x.index))));
      const held = waiting.get(job.name) ?? new Map<number, Item[]>();
      held.set(job.index, [...(held.get(job.index) ?? []), ...job.items]);
      if (held.size < slots.size) {
        waiting.set(job.name, held);
        continue;
      }
      waiting.delete(job.name);
      job.items = [...held.keys()].sort().flatMap((k) => held.get(k)!);
    }
    if (steps.length >= MAX_STEPS) return finish("stopped", `The run did not end after ${MAX_STEPS} steps, so it goes round in circles.`);

    const step: Step = { node: node.name, status: "ok", attempts: 0, sent: "", exposed: [], notes: [] };
    steps.push(step);
    const tries = node.retryOnFail ? Math.min(5, Math.max(2, node.maxTries ?? 3)) : 1;
    let outputs: Item[][] | "wait" = [];
    let error = "";
    do {
      step.attempts++;
      error = "";
      step.sent = "";
      try {
        outputs = await execute(node, job.items, step);
      } catch (e) {
        if (!(e instanceof StepError)) throw e;
        error = e.message;
        step.notes.push(`Try ${step.attempts}: ${error}.`);
      }
    } while (error && step.attempts < tries);

    if (outputs === "wait") {
      step.status = "waiting";
      return finish("waiting", `${node.name} is waiting for an answer. Nothing after it has run.`);
    }
    if (error) {
      step.status = "failed";
      const failed = job.items.map((i) => ({ ...i, json: { error } }));
      if (carriesOnAfterError(node)) outputs = [failed];
      else if (node.onError === "continueErrorOutput") outputs = [[], failed];
      else return finish("stopped", `${node.name} failed: ${error}. Nothing after it has run.`);
      step.notes.push("It is set to carry on after an error, so the run goes on.");
    }
    if (node.alwaysOutputData && outputs.every((x) => !x.length)) outputs[0] = [{ json: {}, from: job.items[0]?.from ?? {} }];
    outputs = outputs.map((items) => items.map((i) => ({ json: i.json, from: { ...i.from, [node.name]: i.json } })));
    done.set(node.name, outputs.flat());
    const following = outputs.flatMap((items, output) =>
      items.length ? (wf.connections[node.name]?.main?.[output] ?? []).map((x) => ({ name: x.node, index: x.index, items })) : [],
    );
    queue.unshift(...following);
  }
  return finish("finished", emails.length ? "Every step ran without an error." : "It ended without an error, and nothing was sent outside the agency.");
}
