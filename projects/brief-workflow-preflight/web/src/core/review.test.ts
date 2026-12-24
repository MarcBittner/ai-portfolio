import { describe, expect, it } from "vitest";
import { draftProblem } from "./draft";
import { dryRun } from "./dryrun";
import { applyFix } from "./fixes";
import { completeSetup, parseWorkflow } from "./parse";
import { analyse } from "./rules";
import { sampleBrief, sampleSetup, sampleWorkflow } from "./sample";
import type { Workflow } from "./types";

const echo = async (prompt: string) => ({ text: `Draft from: ${prompt}`, source: "echo" });

function repaired(): Workflow {
  let wf = sampleWorkflow();
  for (let f; (f = analyse(wf, sampleSetup()).findings.find((x) => x.severity === "stop")); ) wf = applyFix(wf, f, sampleSetup())!;
  return wf;
}
const rush = (over: object) =>
  dryRun({ wf: repaired(), setup: sampleSetup(), brief: { ...sampleBrief(), Turnaround: "Rush", ...over }, answer: "yes", ask: echo });

describe("the repaired workflow on awkward briefs", () => {
  it("leaves the prompt readable when a hidden field is empty", async () => {
    const run = await rush({ "Media budget": "" });
    const sent = run.steps.find((s) => s.node === "Quick drafter")!.sent;
    expect(sent).toContain("Write three campaign ideas");
    expect(sent).toContain("[Product name]");
    expect(sent).not.toContain("[Media budget]");
  });
  it("puts a value with dollar signs back as it was typed", async () => {
    const run = await rush({ "Media budget": "$$640,000 $& more" });
    expect(run.emails[0].body).toContain("Media budget: $$640,000 $& more");
  });
  it("hides a client name with quotation marks, also inside the past work", async () => {
    const setup = sampleSetup();
    const name = 'The "Good" Tea';
    setup.sources[0].rows = [{ client: name, line: "Pour one" }];
    const run = await dryRun({ wf: repaired(), setup, brief: { ...sampleBrief(), Client: name, Turnaround: "Rush" }, answer: "yes", ask: echo });
    expect(run.steps.find((s) => s.node === "Quick drafter")!.sent).not.toContain("Good");
  });
  it("hides the whole product name when the client's name is part of it", async () => {
    const run = await rush({ "Product name": "Alder Lane Tea Moonrise" });
    expect(run.steps.find((s) => s.node === "Quick drafter")!.sent).not.toContain("Moonrise");
    expect(run.emails[0].body).toContain("Product: Alder Lane Tea Moonrise");
  });
});

it("sets aside a draft that wrote a placeholder in another case", () => {
  expect(draftProblem("Meet [product name].", "Product: [Product name]")).toMatch(/placeholder/);
});

it("says so when a branch has a condition in a form it cannot read", async () => {
  const wf = parseWorkflow(JSON.stringify({
    nodes: [
      { name: "W", type: "n8n-nodes-base.webhook" },
      { name: "Old", type: "n8n-nodes-base.if", typeVersion: 1, parameters: { conditions: { string: [{ value1: "a", value2: "b" }] } } },
    ],
    connections: { W: { main: [[{ node: "Old" }]] } },
  }));
  const run = await dryRun({ wf, setup: completeSetup(wf, sampleSetup()), brief: {}, answer: "yes", ask: echo });
  expect(run.steps[1].notes.join()).toMatch(/cannot be read/);
});
