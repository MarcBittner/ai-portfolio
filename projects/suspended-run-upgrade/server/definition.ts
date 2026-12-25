import { LineCounter, isMap, isSeq, parseDocument } from "yaml";
import { type Dict, type Json, refs } from "./resolve.js";
import { TOOLS } from "./tools.js";

export type Kind = "read" | "effect" | "model" | "approval" | "wait";
export type When = { value: Json; over?: number; is?: Json };
export type Step = {
  id: string;
  was?: string;
  kind: Kind;
  tool?: string;
  model?: string;
  task?: string;
  returns?: Record<string, "percent">;
  to?: string;
  show?: Dict;
  until?: string;
  with: Dict;
  when?: When;
  ifDone?: "keep";
  ifMissed?: "skip";
};
export type Trigger = { on: string; where: Dict; input: Dict };
export type Definition = { workflow: string; version: number; note: string; triggers: Trigger[]; dropped: string[]; steps: Step[] };

export const SOURCES = ["slack.message", "linear.issue", "github.comment", "cron", "http"];
const KINDS = ["tool", "model", "approval", "wait"] as const;
const ALLOWED: Record<(typeof KINDS)[number], string[]> = {
  tool: ["with", "if_done", "if_missed"],
  model: ["task", "with", "returns"],
  approval: ["show", "if_missed"],
  wait: [],
};

export class BadDefinition extends Error {
  constructor(readonly problems: { line: number | null; text: string }[]) {
    super(problems.map((p) => (p.line ? `Line ${p.line}: ${p.text}` : p.text)).join("\n"));
  }
}

const isDict = (v: unknown): v is Dict => !!v && typeof v === "object" && !Array.isArray(v);

/** The name a step had in the version before. */
export const oldId = (step: Step) => step.was ?? step.id;

export function parse(source: string): Definition {
  const problems: { line: number | null; text: string }[] = [];
  if (source.length > 20_000) throw new BadDefinition([{ line: null, text: "A definition can have at most 20,000 characters." }]);
  const lines = new LineCounter();
  const doc = parseDocument(source, { lineCounter: lines });
  if (doc.errors.length) {
    throw new BadDefinition(doc.errors.map((e) => ({ line: lines.linePos(e.pos[0]).line, text: e.message.split("\n")[0].replace(/ at line \d+.*$/, "") })));
  }
  let raw: Dict;
  try {
    raw = doc.toJS({ maxAliasCount: 0 });
  } catch {
    throw new BadDefinition([{ line: null, text: "YAML aliases are not used here. Write the value out." }]);
  }
  if (!isDict(raw)) throw new BadDefinition([{ line: 1, text: "Start with workflow, version, triggers and steps." }]);
  const lineOf = (...path: (string | number)[]): number | null => {
    for (let n = path.length; n > 0; n--) {
      const parent = doc.getIn(path.slice(0, n - 1), true) ?? doc.contents;
      const key = path[n - 1];
      const node = isMap(parent) ? parent.items.find((i) => String(i.key) === String(key))?.key : isSeq(parent) ? parent.items[Number(key)] : null;
      const range = (node as { range?: [number, number, number] } | null | undefined)?.range;
      if (range) return lines.linePos(range[0]).line;
    }
    return null;
  };
  const bad = (text: string, ...path: (string | number)[]) => void problems.push({ line: lineOf(...path), text });

  for (const key of Object.keys(raw)) {
    if (!["workflow", "version", "note", "triggers", "dropped", "steps"].includes(key)) bad(`"${key}" is not known here.`, key);
  }
  if (typeof raw.workflow !== "string" || !raw.workflow) bad("workflow needs a name.", "workflow");
  if (!Number.isInteger(raw.version) || Number(raw.version) < 1) bad("version needs a whole number.", "version");
  if (raw.note !== undefined && (typeof raw.note !== "string" || raw.note.length > 200)) bad("note says in at most 200 characters what is new.", "note");
  const dropped = raw.dropped ?? [];
  if (!Array.isArray(dropped) || dropped.some((d) => typeof d !== "string")) bad("dropped is a list of step names.", "dropped");

  const triggers: Trigger[] = [];
  if (!Array.isArray(raw.triggers) || !raw.triggers.length || raw.triggers.length > 10) bad("triggers needs 1 to 10 entries.", "triggers");
  else
    raw.triggers.forEach((t, i) => {
      if (!isDict(t) || !SOURCES.includes(String(t.on))) return bad(`on needs one of ${SOURCES.join(", ")}.`, "triggers", i);
      const where = t.where ?? {};
      const input = t.input ?? {};
      if (!isDict(where) || !isDict(input)) return bad("where and input are lists of name: value.", "triggers", i);
      for (const r of refs(input)) if (!r.startsWith("event.")) bad(`{{${r}}} is not known in a trigger. Use {{event.…}}.`, "triggers", i, "input");
      triggers.push({ on: String(t.on), where, input });
    });

  const steps: Step[] = [];
  const known = new Set<string>();
  const check = (value: Json | undefined, i: number, key: string) => {
    for (const path of refs(value)) {
      const [head, field] = path.split(".");
      if (head === "input") {
        for (const t of triggers) if (!field || !Object.hasOwn(t.input, field)) bad(`{{${path}}} is not filled by the trigger ${t.on}.`, "steps", i, key);
      } else if (!known.has(head)) bad(`{{${path}}} is not known at this point. No earlier step is called ${head}.`, "steps", i, key);
    }
  };
  if (!Array.isArray(raw.steps) || !raw.steps.length || raw.steps.length > 30) bad("steps needs 1 to 30 entries.", "steps");
  else
    raw.steps.forEach((s, i) => {
      if (!isDict(s)) return bad("A step is a list of name: value.", "steps", i);
      const id = String(s.id ?? "");
      if (!/^[a-z][a-z0-9_]{0,23}$/.test(id) || id === "input" || id === "event") return bad("A step needs an id of small letters, digits and _.", "steps", i, "id");
      if (steps.some((x) => x.id === id)) bad(`Two steps are called ${id}.`, "steps", i, "id");
      const kinds = KINDS.filter((k) => Object.hasOwn(s, k));
      if (kinds.length !== 1) return bad(`Step ${id} needs exactly one of ${KINDS.join(", ")}.`, "steps", i);
      const [kind] = kinds;
      for (const key of Object.keys(s)) {
        if (![kind, "id", "was", "when", ...ALLOWED[kind]].includes(key)) bad(`"${key}" is not known in a ${kind} step.`, "steps", i, key);
      }
      if (s.if_done !== undefined && s.if_done !== "keep") bad("if_done can only be keep.", "steps", i, "if_done");
      if (s.if_missed !== undefined && s.if_missed !== "skip") bad("if_missed can only be skip.", "steps", i, "if_missed");
      if (s.was !== undefined && typeof s.was !== "string") bad("was is the old name of the step.", "steps", i, "was");
      const given = s.with ?? {};
      if (!isDict(given)) return bad("with is a list of name: value.", "steps", i, "with");
      const step: Step = {
        id, kind: "read", with: given,
        ...(typeof s.was === "string" && { was: s.was }),
        ...(s.if_done === "keep" && { ifDone: "keep" as const }),
        ...(s.if_missed === "skip" && { ifMissed: "skip" as const }),
      };
      if (kind === "tool") {
        const tool = Object.hasOwn(TOOLS, String(s.tool)) ? TOOLS[String(s.tool)] : undefined;
        if (!tool) return bad(`There is no tool ${s.tool}.`, "steps", i, "tool");
        Object.assign(step, { kind: tool.effect ? "effect" : "read", tool: String(s.tool) });
        for (const p of Object.keys(tool.params)) if (!Object.hasOwn(given, p)) bad(`${s.tool} needs ${p}.`, "steps", i, "with");
        for (const p of Object.keys(given)) if (!Object.hasOwn(tool.params, p)) bad(`${s.tool} takes no ${p}.`, "steps", i, "with", p);
      } else if (kind === "model") {
        const returns = s.returns;
        if (typeof s.task !== "string" || !s.task) bad("A model step needs a task.", "steps", i);
        if (typeof given.text !== "string") bad("A model step reads with: { text: … }.", "steps", i, "with");
        if (!isDict(returns) || Object.keys(returns).length !== 1 || Object.values(returns)[0] !== "percent") bad("returns names one value, and its type is percent.", "steps", i, "returns");
        Object.assign(step, { kind: "model", model: String(s.model), task: String(s.task), returns });
      } else if (kind === "approval") {
        if (typeof s.approval !== "string" || !s.approval) bad("approval names who is asked.", "steps", i, "approval");
        if (!isDict(s.show) || !Object.keys(s.show).length) return bad("An approval needs show, or nobody knows what they agree to.", "steps", i);
        check(s.show, i, "show");
        Object.assign(step, { kind: "approval", to: String(s.approval), show: s.show });
      } else {
        if (typeof s.wait !== "string") bad("wait needs a date, such as 2027-03-22 or {{order.returns_until}}.", "steps", i, "wait");
        check(s.wait, i, "wait");
        Object.assign(step, { kind: "wait", until: String(s.wait) });
      }
      check(given, i, "with");
      if (s.when !== undefined) {
        const w = s.when;
        if (!isDict(w) || !Object.hasOwn(w, "value") || Object.keys(w).length !== 2 || !(typeof w.over === "number" || Object.hasOwn(w, "is")))
          bad("when is { value: …, over: 500 } or { value: …, is: … }.", "steps", i, "when");
        else {
          check(w, i, "when");
          step.when = w as When;
        }
      }
      known.add(id);
      steps.push(step);
    });
  const old = steps.map(oldId);
  old.forEach((o, i) => old.indexOf(o) !== i && bad(`Two steps claim to be the old ${o}.`, "steps", i));
  if (problems.length) throw new BadDefinition(problems.slice(0, 8));
  return { workflow: String(raw.workflow), version: Number(raw.version), note: String(raw.note ?? ""), triggers, dropped: dropped as string[], steps };
}
