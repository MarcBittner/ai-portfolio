import { attachedTo, isRetriever, kindOf, readsRecords, toolKey, unknownTool, callsOut } from "./nodes";
import { triggers } from "./trace";
import type { FlowNode, Setup, Workflow } from "./types";

const LIMIT = 200;
const isObject = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);

/** Reads an n8n export. Throws an Error whose message can be shown as it is. */
export function parseWorkflow(text: string): Workflow {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new Error("This is not valid JSON. In n8n, open the workflow menu, choose Download, and paste the whole file.");
  }
  if (!isObject(raw) || !Array.isArray(raw.nodes) || !raw.nodes.length) {
    throw new Error("There are no steps in it. An n8n export has a list called \"nodes\".");
  }
  if (raw.nodes.length > LIMIT) throw new Error(`It has ${raw.nodes.length} steps. This check reads up to ${LIMIT}.`);
  const names = new Set<string>();
  const nodes = raw.nodes.map((n: unknown, i: number): FlowNode => {
    if (!isObject(n) || typeof n.name !== "string" || !n.name || typeof n.type !== "string") throw new Error(`Step ${i + 1} has no name or no type.`);
    if (names.has(n.name)) throw new Error(`There are two steps named "${n.name}". n8n needs each name once.`);
    names.add(n.name);
    const position = Array.isArray(n.position) && n.position.every((p) => typeof p === "number") ? (n.position as [number, number]) : undefined;
    const form = isObject(n.parameters) && isObject(n.parameters.formFields) ? n.parameters.formFields.values : undefined;
    if (form !== undefined && (!Array.isArray(form) || !form.every(isObject))) throw new Error(`The form fields of "${n.name}" cannot be read.`);
    return { ...n, name: n.name, type: n.type, position, parameters: isObject(n.parameters) ? n.parameters : {} };
  });
  const connections: Workflow["connections"] = {};
  const links = raw.connections ?? {};
  if (!isObject(links)) throw new Error("The list of connections cannot be read.");
  for (const [from, types] of Object.entries(links)) {
    if (!isObject(types)) throw new Error(`The connections of "${from}" cannot be read.`);
    if (!names.has(from)) throw new Error(`A connection starts at "${from}", and no step has that name.`);
    connections[from] = {};
    for (const [type, slots] of Object.entries(types)) {
      if (!Array.isArray(slots)) throw new Error(`The connections of "${from}" cannot be read.`);
      connections[from][type] = slots.map((slot: unknown) => {
        if (slot === null || slot === undefined) return [];
        if (!Array.isArray(slot)) throw new Error(`The connections of "${from}" cannot be read.`);
        return slot.map((t: unknown) => {
          const node = isObject(t) ? t.node : undefined;
          if (typeof node !== "string" || !names.has(node)) throw new Error(`"${from}" is connected to "${String(node)}", and no step has that name.`);
          return { node, type: String((t as { type?: string }).type ?? "main"), index: Number((t as { index?: number }).index ?? 0) };
        });
      });
    }
  }
  const wf: Workflow = {
    ...raw, name: typeof raw.name === "string" && raw.name ? raw.name : "Pasted workflow", nodes, connections,
    settings: isObject(raw.settings) ? raw.settings : {},
  };
  if (!triggers(wf).length) throw new Error("There is no trigger, so nothing starts it. Add the form, webhook or schedule step that does.");
  return wf;
}

/** Adds a row for every tool, brief field and library the lists do not know yet, each at its strictest. */
export function completeSetup(wf: Workflow, setup: Setup): Setup {
  const out = structuredClone(setup);
  for (const node of wf.nodes) {
    const form = node.parameters.formFields as { values?: { fieldLabel?: string; fieldName?: string }[] } | undefined;
    if (kindOf(node) === "trigger" && Array.isArray(form?.values)) {
      for (const f of form.values) {
        const name = f.fieldLabel ?? f.fieldName;
        if (name && !out.fields.some((x) => x.name === name)) out.fields.push({ name, level: 2 });
      }
    }
    const attached = attachedTo(wf, node.name);
    const services = [...(kindOf(node) === "service" || (kindOf(node) === "code" && callsOut(node)) ? [node] : []), ...attached];
    for (const s of services) {
      const key = toolKey(s);
      if (/^(agent|chain)/i.test(key) && attached.length) continue;
      if (!out.tools.some((x) => x.key === key)) out.tools.push(unknownTool(key));
      if ((readsRecords(s) || isRetriever(s)) && !out.sources.some((x) => x.node === s.name)) {
        out.sources.push({ node: s.name, holds: "all", level: 1, clientColumn: "client", rows: [] });
      }
    }
  }
  return out;
}
