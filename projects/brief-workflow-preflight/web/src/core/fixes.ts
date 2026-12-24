import { mapTexts, isApproval, shortType, texts } from "./nodes";
import { segments, type Ref } from "./expr";
import { analyse, fieldLevel, type Finding } from "./rules";
import { parentsOf, refsOf, trace, triggers, type Trace } from "./trace";
import type { FlowNode, Setup, Target, Workflow } from "./types";

const quote = (s: string) => `'${s.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`;
const stepRef = (node: string, path: string[]) =>
  `$(${quote(node)}).first().json${path.map((p) => (/^[A-Za-z_$][\w$]*$/.test(p) ? `.${p}` : /^\d+$/.test(p) ? `[${p}]` : `[${quote(p)}]`)).join("")}`;

export const FIX_LABEL: Record<Finding["rule"], string> = {
  leak: "Hide these values from the tool",
  wall: "Keep only this client's work",
  review: "Hold it until a person says yes",
  silent: "Retry, then stop",
  missing: "",
};

/** Rewrites references inside expressions, last one first so that earlier positions stay valid. */
function rewriteRefs(value: string, change: (ref: Ref, source: string) => string | null): string {
  let out = value;
  for (const ref of refsOf(value).sort((a, b) => b.start - a.start)) {
    const next = change(ref, value.slice(ref.start, ref.end));
    if (next !== null) out = out.slice(0, ref.start) + next + out.slice(ref.end);
  }
  return out;
}

function freeName(wf: Workflow, name: string): string {
  const taken = new Set(wf.nodes.map((n) => n.name));
  if (!taken.has(name)) return name;
  let i = 2;
  while (taken.has(`${name} ${i}`)) i++;
  return `${name} ${i}`;
}

const link = (node: string): Target => ({ node, type: "main", index: 0 });
const clone = (wf: Workflow): Workflow => structuredClone(wf);
const nodeIn = (wf: Workflow, name: string) => wf.nodes.find((n) => n.name === name)!;

/** Adds steps to the canvas just before `x`, moving what is to the right out of the way. */
function place(wf: Workflow, added: FlowNode[], x: number, y: number) {
  const step = 220;
  for (const n of wf.nodes) if (n.position && n.position[0] >= x) n.position = [n.position[0] + step * added.length, n.position[1]];
  added.forEach((n, i) => (n.position = [x + step * i, y]));
  wf.nodes.push(...added);
}

const yesNode = (name: string): FlowNode => ({
  id: `preflight-${name}`, name, type: "n8n-nodes-base.if", typeVersion: 2.2,
  parameters: {
    conditions: {
      options: { caseSensitive: true, leftValue: "", typeValidation: "loose", version: 2 },
      combinator: "and",
      conditions: [{ id: "yes", leftValue: "={{ $json.data.approved }}", rightValue: "", operator: { type: "boolean", operation: "true", singleValue: true } }],
    },
    options: {},
  },
});

function hideValues(wf: Workflow, f: Finding, setup: Setup, t: Trace): Workflow | null {
  const out = clone(wf);
  const node = nodeIn(out, f.node);
  const form = triggers(wf).find((name) => t.reached.has(name));
  if (!form || shortType(nodeIn(wf, form)) !== "formTrigger") return null;
  if (f.fields.some((name) => !setup.fields.some((x) => x.name === name))) return null;
  const covered = new Set<string>();
  const level = (name: string) => fieldLevel(setup.fields.find((x) => x.name === name), setup.goLive);
  node.parameters = mapTexts(node.parameters, (value) =>
    rewriteRefs(value, (ref, source) => {
      const { labels } = t.lookup(node.name, ref);
      // A product name often holds the client's name, so the more secret one goes first and is hidden whole.
      const hits = f.fields.filter((name) => labels.has(`field:${name}`)).sort((a, b) => level(b) - level(a));
      if (!hits.length || !ref.path.length) return null;
      hits.forEach((h) => covered.add(h));
      return source + hits.map((h) => {
        const mark = quote(`[${h}]`);
        // An empty field would match between all letters. Records turned into JSON carry quotation marks as \".
        const value = `${stepRef(form, [h])} || ${mark}`;
        return `.replaceAll(${value}, ${mark}).replaceAll(JSON.stringify(${value}).slice(1, -1), ${mark})`;
      }).join("");
    }),
  );
  if (!covered.size) return null;

  // The reply will hold placeholders, so every later step that may see the real value gets it back.
  for (const later of out.nodes) {
    if (later.name === f.node || !t.reached.has(later.name)) continue;
    later.parameters = mapTexts(later.parameters, (value) =>
      rewriteRefs(value, (ref, source) => {
        const from = ref.node ? [ref.node] : t.producers(later.name);
        if (!ref.path.length || from.length !== 1 || from[0] !== f.node) return null;
        // A function, because replaceAll reads $& and $$ in a plain replacement text as commands.
        return source + [...covered].map((h) => `.replaceAll(${quote(`[${h}]`)}, () => ${stepRef(form, [h])})`).join("");
      }),
    );
  }
  return out;
}

function keepOwnClient(wf: Workflow, f: Finding, setup: Setup, t: Trace): Workflow | null {
  const library = f.other!;
  const column = setup.sources.find((s) => s.node === library)?.clientColumn;
  const form = triggers(wf).find((name) => t.reached.has(name));
  if (!t.reached.has(library) || !column || !form || f.node !== library) return null;
  const out = clone(wf);
  const name = freeName(out, "Only this client's work");
  const filter: FlowNode = {
    id: `preflight-${name}`, name, type: "n8n-nodes-base.filter", typeVersion: 2.2,
    // Without this, a client with no past work would end the run here without a word.
    alwaysOutputData: true,
    parameters: {
      conditions: {
        options: { caseSensitive: true, leftValue: "", typeValidation: "loose", version: 2 },
        combinator: "and",
        conditions: [{
          id: "client", leftValue: `={{ ${stepRef("", [column]).replace(/^\$\(''\)\.first\(\)\.json/, "$json")} }}`,
          rightValue: `={{ ${stepRef(form, [setup.clientField])} }}`, operator: { type: "string", operation: "equals" },
        }],
      },
      options: {},
    },
  };
  for (const node of out.nodes) {
    node.parameters = mapTexts(node.parameters, (value) =>
      rewriteRefs(value, (ref, source) => (ref.node === library ? source.replace(library, name) : null)),
    );
  }
  const at = nodeIn(out, library).position ?? [0, 0];
  place(out, [filter], at[0] + 220, at[1]);
  out.connections[name] = { main: [out.connections[library]?.main?.[0] ?? []] };
  out.connections[library] = { ...out.connections[library], main: [[link(name)]] };
  return out;
}

function readTheAnswer(wf: Workflow, ask: string): Workflow {
  const out = clone(wf);
  const name = freeName(out, `Yes from ${ask}?`);
  const at = nodeIn(out, ask).position ?? [0, 0];
  place(out, [yesNode(name)], at[0] + 220, at[1]);
  out.connections[name] = { main: [out.connections[ask]?.main?.[0] ?? [], []] };
  out.connections[ask] = { ...out.connections[ask], main: [[link(name)]] };
  return out;
}

function askFirst(wf: Workflow, f: Finding, t: Trace): Workflow | null {
  const out = clone(wf);
  const send = nodeIn(out, f.node);
  const at = send.position ?? [0, 0];
  const added: FlowNode[] = [];
  const makers = t.producers(send.name);
  let before = makers[0];
  if (makers.length !== 1) {
    before = freeName(out, `Draft for ${send.name}`);
    added.push({ id: `preflight-${before}`, name: before, type: "n8n-nodes-base.noOp", typeVersion: 1, parameters: {} });
  }
  // After the approval step `$json` is the answer, so the email has to name the step that wrote the draft.
  const named = (value: string) => rewriteRefs(value, (ref) => (ref.node === null ? stepRef(before, ref.path) : null));
  const drafts = texts(send.parameters).flatMap(({ value }) => {
    const next = named(value);
    return segments(value).flatMap((s, i) =>
      s.kind === "code" && s.ast && t.ofText(send.name, `={{${value.slice(s.start, s.end)}}}`).has(`ai:${f.other}`)
        ? [segments(next)[i]].map((n) => `{{ ${next.slice(n.start, n.end).trim()} }}`)
        : [],
    );
  });
  if (!drafts.length) return null;
  const ask = freeName(out, `Ask account lead about: ${send.name}`);
  const yes = freeName(out, `Yes to: ${send.name}?`);
  const slack = wf.nodes.find((n) => shortType(n) === "slack" && isApproval(n));
  added.push(
    {
      id: `preflight-${ask}`, name: ask, type: "n8n-nodes-base.slack", typeVersion: 2.3,
      ...(slack?.credentials ? { credentials: slack.credentials } : {}),
      parameters: {
        resource: "message", operation: "sendAndWait", select: "channel",
        channelId: slack?.parameters.channelId ?? { __rl: true, value: "account-leads", mode: "name" },
        message: `=OK to send this to the client?\n\n${[...new Set(drafts)].join("\n\n")}`,
        approvalOptions: { values: { approvalType: "double" } }, options: {},
      },
    },
    yesNode(yes),
  );
  send.parameters = mapTexts(send.parameters, named);
  const parents = parentsOf(out, send.name);
  for (const { from, output } of parents) {
    out.connections[from].main[output] = (out.connections[from].main[output] ?? []).map((x) => (x.node === send.name ? link(added[0].name) : x));
  }
  place(out, added, at[0], at[1]);
  added.forEach((n, i) => (out.connections[n.name] = { main: [[link(added[i + 1]?.name ?? send.name)]] }));
  return out;
}

function retryThenStop(wf: Workflow, f: Finding): Workflow {
  const out = clone(wf);
  const node = nodeIn(out, f.node);
  delete node.onError;
  delete node.continueOnFail;
  Object.assign(node, { retryOnFail: true, maxTries: 3, waitBetweenTries: 2000 });
  return out;
}

/** The changed workflow, or null when no automatic change settles this finding without adding another. */
export function applyFix(wf: Workflow, f: Finding, setup: Setup): Workflow | null {
  const t = trace(wf, setup);
  const before = new Set(analyse(wf, setup).findings.map((x) => x.id));
  const settles = (next: Workflow | null) => {
    if (!next) return false;
    const after = analyse(next, setup).findings;
    return !after.some((x) => x.id === f.id || (x.severity === "stop" && !before.has(x.id)));
  };
  const options: (() => Workflow | null)[] = [];
  if (f.rule === "leak" && f.other !== "outside") options.push(() => hideValues(wf, f, setup, t));
  if (f.rule === "wall") options.push(() => keepOwnClient(wf, f, setup, t));
  if (f.rule === "silent" && f.id !== "silent:*" && wf.nodes.find((n) => n.name === f.node)?.onError !== "continueErrorOutput") options.push(() => retryThenStop(wf, f));
  if (f.rule === "review") {
    for (const n of wf.nodes) if (t.reached.has(n.name) && isApproval(n)) options.push(() => readTheAnswer(wf, n.name));
    options.push(() => askFirst(wf, f, t));
  }
  for (const make of options) {
    const next = make();
    if (settles(next)) return next;
  }
  return null;
}

export const fixable = (wf: Workflow, f: Finding, setup: Setup) => applyFix(wf, f, setup) !== null;
