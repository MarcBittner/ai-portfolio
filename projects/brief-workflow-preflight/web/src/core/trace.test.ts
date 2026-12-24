import { describe, expect, it } from "vitest";
import { analyse } from "./rules";
import { sampleSetup } from "./sample";
import type { FlowNode, Workflow } from "./types";

/** A straight or branched flow in a few lines: each link is [from, to, output index]. */
export function flow(nodes: FlowNode[], links: [string, string, number?][]): Workflow {
  const connections: Workflow["connections"] = {};
  for (const [from, to, out = 0] of links) {
    const main = ((connections[from] ??= { main: [] }).main ??= []);
    while (main.length <= out) main.push([]);
    main[out]!.push({ node: to, type: "main", index: 0 });
  }
  return { name: "t", nodes, connections, settings: { errorWorkflow: "x" } };
}
const n = (name: string, type: string, parameters: Record<string, unknown> = {}, extra = {}): FlowNode =>
  ({ name, type: `n8n-nodes-base.${type}`, typeVersion: 3.4, parameters, ...extra });
const FIELDS = ["Client", "Product name", "Audience", "Media budget", "Client contact email", "Turnaround"];
const form = n("Form", "formTrigger", { formFields: { values: FIELDS.map((fieldLabel) => ({ fieldLabel })) } });
const set = (name: string, values: Record<string, string>, extra = {}) =>
  n(name, "set", { assignments: { assignments: Object.entries(values).map(([k, value]) => ({ name: k, value, type: "string" })) }, ...extra });
const quick = (body: string, extra = {}) =>
  n("Quick", "httpRequest", { url: "https://api.quickdraft.example/v1", jsonBody: body }, extra);
const stops = (wf: Workflow, setup = sampleSetup()) =>
  analyse(wf, setup).findings.filter((f) => f.severity === "stop").map((f) => f.id);
const leaked = (wf: Workflow, setup = sampleSetup()) =>
  analyse(wf, setup).findings.filter((f) => f.rule === "leak").flatMap((f) => f.fields).sort();

describe("where a confidential field can end up", () => {
  const through = (value: string, body: string) =>
    flow([form, set("Prep", { note: value }), quick(body)], [["Form", "Prep"], ["Prep", "Quick"]]);

  it("is followed through a renamed field", () => {
    expect(leaked(through("=For {{ $json['Product name'] }}", "={{ $json.note }}"))).toEqual(["Product name"]);
  });
  it("is not reported when the tool only gets a public field", () => {
    expect(leaked(through("={{ $json.Audience }}", "={{ $json.note }}"))).toEqual([]);
  });
  it("is found when a step reaches back past the one before it", () => {
    expect(leaked(through("x", "={{ $('Form').item.json['Media budget'] }}"))).toEqual(["Media budget"]);
    expect(leaked(through("x", "={{ $node[\"Form\"].json['Media budget'] }}"))).toEqual(["Media budget"]);
  });
  it("covers a field picked by code inside the expression", () => {
    expect(leaked(through("={{ $json['Media budget'].toLowerCase() }}", "={{ [1].map(() => $json.note)[0] }}"))).toEqual(["Media budget"]);
  });
  it("treats an unreadable expression as carrying everything the step was given", () => {
    const wf = flow([form, quick("={{ $json.( }}")], [["Form", "Quick"]]);
    expect(leaked(wf)).toEqual(["Client", "Client contact email", "Media budget", "Product name"]);
  });
  it("treats a code step as passing everything on", () => {
    const wf = flow([form, n("Code", "code", { jsCode: "return $input.all()" }), quick("={{ $json.anything }}")],
      [["Form", "Code"], ["Code", "Quick"]]);
    expect(leaked(wf)).toContain("Product name");
  });
  it("survives a trip through an AI tool: the reply still counts as carrying the brief", () => {
    const writer = n("Writer", "openAi", { messages: { values: [{ content: "={{ $json['Product name'] }}" }] } }, { type: "@n8n/n8n-nodes-langchain.openAi" });
    const wf = flow([form, writer, quick("={{ $json.message.content }}")], [["Form", "Writer"], ["Writer", "Quick"]]);
    expect(leaked(wf)).toEqual(["Product name"]);
  });
  it("passes through a switched-off step, as the real engine does", () => {
    const off = { ...set("Prep", { note: "x" }), disabled: true };
    expect(leaked(flow([form, off, quick("={{ $json['Product name'] }}")], [["Form", "Prep"], ["Prep", "Quick"]]))).toEqual(["Product name"]);
  });
  it("ignores steps nothing leads to", () => {
    expect(stops(flow([form, quick("={{ $('Form').item.json['Product name'] }}")], []))).toEqual([]);
  });
  it("ends when the flow loops back on itself", () => {
    const wf = flow([form, set("Prep", { note: "={{ $json['Product name'] }}{{ $json.note }}" }), quick("={{ $json.note }}")],
      [["Form", "Prep"], ["Prep", "Quick"], ["Quick", "Prep"]]);
    expect(leaked(wf)).toEqual(["Product name"]);
  });
  it("follows the model attached under an agent step", () => {
    const agent = n("Agent", "agent", { promptType: "define", text: "={{ $json['Product name'] }}" }, { type: "@n8n/n8n-nodes-langchain.agent" });
    const model = n("Model", "x", {}, { type: "@n8n/n8n-nodes-langchain.lmChatFreebie" });
    const wf = flow([form, agent, model], [["Form", "Agent"]]);
    wf.connections.Model = { ai_languageModel: [[{ node: "Agent", type: "ai_languageModel", index: 0 }]] };
    expect(leaked(wf)).toEqual(["Product name"]);
  });
});

describe("hiding a value before a tool sees it", () => {
  const hidden = (value: string, body: string) =>
    flow([form, set("Prep", { note: value }), quick(body)], [["Form", "Prep"], ["Prep", "Quick"]]);
  const cover = "={{ $json.note.replaceAll($('Form').first().json['Product name'], '[Product name]') }}";

  it("clears the field when the value arrives unchanged", () => {
    expect(leaked(hidden("=For {{ $json['Product name'] }}", cover))).toEqual([]);
  });
  it("does not clear it when the value was changed on the way", () => {
    expect(leaked(hidden("=For {{ $json['Product name'].toUpperCase() }}", cover))).toEqual(["Product name"]);
  });
  it("does not clear it with replace, which only covers the first mention", () => {
    expect(leaked(hidden("=For {{ $json['Product name'] }}", cover.replace("replaceAll", "replace")))).toEqual(["Product name"]);
  });
  it("clears only the field it names", () => {
    expect(leaked(hidden("={{ $json['Product name'] }} {{ $json['Media budget'] }}", cover))).toEqual(["Media budget"]);
  });
});

describe("the agency's own rules decide", () => {
  const wf = flow([form, quick("={{ $json['Product name'] }} {{ $json['Media budget'] }} {{ $json.Client }}")], [["Form", "Quick"]]);
  const withTool = (t: object, goLive = "2027-01-11") => {
    const s = sampleSetup();
    Object.assign(s.tools[0], t);
    s.goLive = goLive;
    return leaked(wf, s);
  };
  it("climbs one step at a time", () => {
    expect(withTool({})).toEqual(["Client", "Media budget", "Product name"]);
    expect(withTool({ agreement: true })).toEqual(["Client", "Media budget", "Product name"]);
    expect(withTool({ agreement: true, trains: false })).toEqual(["Media budget", "Product name"]);
    expect(withTool({ agreement: true, trains: false, keepsDays: 30 })).toEqual(["Product name"]);
    expect(withTool({ agreement: true, trains: false, keepsDays: 0 })).toEqual([]);
  });
  it("lifts the embargo on launch day, not the day before, and never for the budget", () => {
    expect(withTool({}, "2027-02-05")).toContain("Product name");
    expect(withTool({}, "2027-02-06")).toEqual(["Client", "Media budget"]);
  });
  it("lets nothing but public fields into a tool nobody registered", () => {
    const other = flow([form, n("X", "httpRequest", { url: "https://new-tool.example/x", jsonBody: "={{ $json.Client }}" })], [["Form", "X"]]);
    expect(leaked(other)).toEqual(["Client"]);
  });
  it("treats a brief field missing from the data sheet as confidential", () => {
    const s = sampleSetup();
    s.fields = s.fields.filter((f) => f.name !== "Audience");
    expect(leaked(flow([form, quick("={{ $json.Audience }}")], [["Form", "Quick"]]), s)).toEqual(["Audience"]);
  });
});

describe("a person approves before anything leaves the agency", () => {
  const writer = n("Writer", "openAi", { messages: { values: [{ content: "Write" }] } }, { type: "@n8n/n8n-nodes-langchain.openAi" });
  const ask = (message: string, type = "double", options = {}) => n("Ask", "slack", {
    operation: "sendAndWait", message, approvalOptions: { values: { approvalType: type } }, options });
  const yes = (operation = "true", combinator = "and") => n("Yes?", "if", { conditions: { combinator, conditions: [
    { leftValue: "={{ $json.data.approved }}", rightValue: "", operator: { type: "boolean", operation, singleValue: true } }] } });
  const mail = n("Mail", "gmail", { sendTo: "={{ $('Form').first().json['Client contact email'] }}", message: "={{ $('Writer').first().json.message.content }}" });
  const shown = "={{ $json.message.content }}";
  const line = (askNode: FlowNode, gate: FlowNode, out = 0) =>
    flow([form, writer, askNode, gate, mail], [["Form", "Writer"], ["Writer", "Ask"], ["Ask", "Yes?"], ["Yes?", "Mail", out]]);
  const review = (wf: Workflow) => analyse(wf, sampleSetup()).findings.filter((f) => f.rule === "review").length;

  it("stops AI text that goes straight to the client", () => {
    expect(review(flow([form, writer, mail], [["Form", "Writer"], ["Writer", "Mail"]]))).toBe(1);
  });
  it("accepts a draft shown to a person whose yes is checked", () => {
    expect(review(line(ask(shown), yes()))).toBe(0);
  });
  it("stops when the answer is never read", () => {
    expect(review(flow([form, writer, ask(shown), mail], [["Form", "Writer"], ["Writer", "Ask"], ["Ask", "Mail"]]))).toBe(1);
  });
  it("stops when the email hangs off the no branch", () => {
    expect(review(line(ask(shown), yes(), 1))).toBe(1);
    expect(review(line(ask(shown), yes("false"), 1))).toBe(0);
  });
  it("stops when the person was never shown the draft", () => {
    expect(review(line(ask("OK to send?"), yes()))).toBe(1);
  });
  it("needs no check after an approve-only button, unless the wait can run out", () => {
    const direct = (a: FlowNode) => flow([form, writer, a, mail], [["Form", "Writer"], ["Writer", "Ask"], ["Ask", "Mail"]]);
    expect(review(direct(ask(shown, "single")))).toBe(0);
    expect(review(direct(ask(shown, "single", { limitWaitTime: { values: { resumeAmount: 1 } } })))).toBe(1);
  });
  it("stops when a second AI step rewrites the approved text", () => {
    const wf = line(ask(shown), yes());
    const second = { ...writer, name: "Polish" };
    wf.nodes.push(second);
    wf.connections["Yes?"].main[0] = [{ node: "Polish", type: "main", index: 0 }];
    wf.connections.Polish = { main: [[{ node: "Mail", type: "main", index: 0 }]] };
    wf.nodes[4] = { ...mail, parameters: { ...mail.parameters, message: "={{ $json.message.content }}" } };
    expect(review(wf)).toBe(1);
  });
  it("does not count a switched-off approval", () => {
    expect(review(line({ ...ask(shown), disabled: true }, yes()))).toBe(1);
  });
  it("leaves mail inside the agency alone", () => {
    const inside = { ...mail, parameters: { ...mail.parameters, sendTo: "team@agency.example" } };
    expect(review(flow([form, writer, inside], [["Form", "Writer"], ["Writer", "Mail"]]))).toBe(0);
  });
});

describe("one client's work stays out of another client's draft", () => {
  const library = n("Past work library", "googleSheets", { operation: "read" });
  const filter = (over: object = {}, combinator = "and", more: object[] = []) => n("Own", "filter", { conditions: { combinator, conditions: [
    { leftValue: "={{ $json.client }}", rightValue: "={{ $('Form').first().json.Client }}", operator: { type: "string", operation: "equals" }, ...over }, ...more] } });
  const writer = n("Writer", "openAi", { messages: { values: [{ content: "={{ $json.line }}" }] } }, { type: "@n8n/n8n-nodes-langchain.openAi" });
  const wall = (f: FlowNode, w = writer) => stops(flow([form, library, f, w],
    [["Form", "Past work library"], ["Past work library", "Own"], ["Own", "Writer"]])).filter((id) => id.startsWith("wall")).length;

  it("stops the whole library going into a prompt", () => {
    expect(wall(n("Own", "noOp"))).toBe(1);
  });
  it("accepts a filter on this brief's client", () => {
    expect(wall(filter())).toBe(0);
  });
  it("rejects filters that only look right", () => {
    expect(wall(filter({ operator: { type: "string", operation: "contains" } }))).toBe(1);
    expect(wall(filter({ leftValue: "={{ $json.campaign }}" }))).toBe(1);
    expect(wall(filter({ rightValue: "Alder Lane Tea" }))).toBe(1);
    expect(wall(filter({}, "or", [{ leftValue: "a", rightValue: "a", operator: { type: "string", operation: "equals" } }]))).toBe(1);
  });
  it("sees a prompt that reaches back past the filter", () => {
    const back = { ...writer, parameters: { messages: { values: [{ content: "={{ JSON.stringify($('Past work library').all()) }}" }] } } };
    expect(wall(filter(), back)).toBe(1);
  });
});

describe("a failed step does not carry on in silence", () => {
  const mail = n("Mail", "gmail", { sendTo: "team@client.example", message: "Hi" });
  const run = (extra: object) => analyse(flow([form, quick("hi", extra), mail], [["Form", "Quick"], ["Quick", "Mail"]]), sampleSetup())
    .findings.filter((f) => f.rule === "silent").map((f) => f.severity);
  it("stops carry-on-after-error when the client is downstream", () => {
    expect(run({ onError: "continueRegularOutput" })).toEqual(["stop"]);
    expect(run({ continueOnFail: true })).toEqual(["stop"]);
    expect(run({})).toEqual([]);
  });
  it("warns about an error branch that leads nowhere", () => {
    expect(run({ onError: "continueErrorOutput" })).toEqual(["warn"]);
  });
});

describe("broken references", () => {
  const ids = (wf: Workflow) => analyse(wf, sampleSetup()).findings.filter((f) => f.rule === "missing").length;
  it("names a field the step before does not give", () => {
    expect(ids(flow([form, set("Prep", { a: "={{ $json.Audiense }}" })], [["Form", "Prep"]]))).toBe(1);
    expect(ids(flow([form, set("Prep", { a: "={{ $json.Audience }}" })], [["Form", "Prep"]]))).toBe(0);
  });
  it("notices braces that were never switched to an expression", () => {
    expect(ids(flow([form, set("Prep", { a: "{{ $json.Audience }}" })], [["Form", "Prep"]]))).toBe(1);
  });
});
