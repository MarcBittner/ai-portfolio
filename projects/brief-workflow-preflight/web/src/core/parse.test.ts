import { describe, expect, it } from "vitest";
import { completeSetup, parseWorkflow } from "./parse";
import { sampleSetup, sampleWorkflow } from "./sample";

const text = (x: unknown) => JSON.stringify(x);

describe("reading a pasted export", () => {
  it("accepts the sample and a bare copy from the canvas", () => {
    expect(parseWorkflow(text(sampleWorkflow())).nodes).toHaveLength(10);
    const { nodes, connections } = sampleWorkflow();
    expect(parseWorkflow(text({ nodes, connections })).name).toBe("Pasted workflow");
  });
  it.each([
    ["not json", "{", /not valid JSON/],
    ["a list", "[]", /no steps/],
    ["no nodes", "{}", /no steps/],
    ["broken node", text({ nodes: [{ name: 1 }] }), /step 1/i],
    ["twins", text({ nodes: [{ name: "A", type: "x.set" }, { name: "A", type: "x.set" }] }), /two steps named "A"/],
    ["no trigger", text({ nodes: [{ name: "A", type: "n8n-nodes-base.set" }] }), /nothing starts it/],
    ["dangling link", text({ nodes: [{ name: "A", type: "x.webhook" }], connections: { A: { main: [[{ node: "B" }]] } } }), /"B"/],
    ["bad form", text({ nodes: [{ name: "A", type: "x.webhook", parameters: { formFields: { values: [null] } } }] }), /form fields of "A"/],
    ["bad links", text({ nodes: [{ name: "A", type: "x.webhook" }], connections: { A: { main: 5 } } }), /connections/],
  ])("explains %s", (_name, input, message) => {
    expect(() => parseWorkflow(input)).toThrow(message);
  });
  it("adds unknown tools, fields and libraries at the strictest setting", () => {
    const wf = parseWorkflow(text({
      nodes: [
        { name: "F", type: "n8n-nodes-base.formTrigger", parameters: { formFields: { values: [{ fieldLabel: "Embargo note" }] } } },
        { name: "R", type: "n8n-nodes-base.notion", parameters: { operation: "getAll" } },
      ],
      connections: { F: { main: [[{ node: "R", type: "main", index: 0 }]] } },
    }));
    const s = completeSetup(wf, sampleSetup());
    expect(s.fields.find((f) => f.name === "Embargo note")!.level).toBe(2);
    expect(s.tools.find((t) => t.key === "notion")).toMatchObject({ agreement: false, trains: true });
    expect(s.sources.find((x) => x.node === "R")!.holds).toBe("all");
  });
});
