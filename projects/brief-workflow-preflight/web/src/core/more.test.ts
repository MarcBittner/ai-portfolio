import { describe, expect, it } from "vitest";
import { dryRun } from "./dryrun";
import { applyFix } from "./fixes";
import { layout } from "./layout";
import { completeSetup, parseWorkflow } from "./parse";
import { analyse } from "./rules";
import { runSheet } from "./runsheet";
import { sampleBrief, sampleSetup, sampleWorkflow } from "./sample";

const ask = async () => ({ text: "ok", source: "x" });

it("draws no two steps on the same spot, also after the fixes", () => {
  let wf = sampleWorkflow();
  for (let f; (f = analyse(wf, sampleSetup()).findings.find((x) => x.severity === "stop")); ) wf = applyFix(wf, f, sampleSetup())!;
  for (const w of [sampleWorkflow(), wf]) {
    const spots = [...layout(w).values()].map((s) => `${s.column}/${s.lane}`);
    expect(spots).toHaveLength(w.nodes.length);
    expect(new Set(spots).size).toBe(spots.length);
  }
  const sheet = runSheet(wf, sampleSetup(), analyse(wf, sampleSetup()));
  expect(sheet).toContain("No blocking problem found.");
  expect(sheet).toContain("Quick drafter: tries 3 times, then stops the run");
  expect(runSheet(sampleWorkflow(), sampleSetup(), analyse(sampleWorkflow(), sampleSetup()))).toContain("Not ready: 5 open problems.");
});

describe("a workflow the visitor brings", () => {
  const pasted = JSON.stringify({
    nodes: [
      { name: "Hook", type: "n8n-nodes-base.webhook", parameters: {} },
      { name: "Shape", type: "n8n-nodes-base.code", parameters: { jsCode: "return $input.all().map(i => ({ json: { ask: 'Do ' + i.json.body.Client } }))" } },
      { name: "Agent", type: "@n8n/n8n-nodes-langchain.agent", parameters: { promptType: "define", text: "={{ $json.ask }}" } },
      { name: "Model", type: "@n8n/n8n-nodes-langchain.lmChatAnthropic", parameters: {} },
      { name: "Shelf", type: "@n8n/n8n-nodes-langchain.vectorStorePinecone", parameters: { mode: "retrieve-as-tool" } },
      { name: "Post", type: "n8n-nodes-base.wordpress", parameters: { operation: "create", content: "={{ $json.output }}" } },
    ],
    connections: {
      Hook: { main: [[{ node: "Shape" }]] }, Shape: { main: [[{ node: "Agent" }]] }, Agent: { main: [[{ node: "Post" }]] },
      Model: { ai_languageModel: [[{ node: "Agent", type: "ai_languageModel" }]] }, Shelf: { ai_tool: [[{ node: "Agent", type: "ai_tool" }]] },
    },
  });
  const wf = parseWorkflow(pasted);
  const setup = completeSetup(wf, sampleSetup());

  it("is traced through code, an agent, its model and its document store", () => {
    const ids = analyse(wf, setup).findings.filter((f) => f.severity === "stop").map((f) => f.id);
    expect(ids).toEqual(expect.arrayContaining(["leak:Agent:lmChatAnthropic", "leak:Agent:vectorStorePinecone", "wall:Shelf", "review:Post:Agent"]));
  });
  it("runs, with its code step really executed", async () => {
    const run = await dryRun({ wf, setup, brief: sampleBrief(), answer: "yes", ask });
    expect(run.end).toBe("finished");
    expect(run.steps.find((s) => s.node === "Agent")!.sent).toContain("Do Alder Lane Tea");
    expect(run.emails[0].body).toContain("ok");
  });
  it("stops a run that goes round in circles", async () => {
    const loop = parseWorkflow(JSON.stringify({
      nodes: [{ name: "W", type: "n8n-nodes-base.webhook" }, { name: "A", type: "n8n-nodes-base.noOp" }],
      connections: { W: { main: [[{ node: "A" }]] }, A: { main: [[{ node: "A" }]] } },
    }));
    expect((await dryRun({ wf: loop, setup, brief: {}, answer: "yes", ask })).end).toBe("stopped");
  });
  it("reports failing code as a failed step", async () => {
    const bad = parseWorkflow(pasted.replace("return $input", "throw new Error('boom'); return $input"));
    const run = await dryRun({ wf: bad, setup, brief: sampleBrief(), answer: "yes", ask });
    expect(run).toMatchObject({ end: "stopped" });
    expect(run.endNote).toContain("boom");
  });
});
