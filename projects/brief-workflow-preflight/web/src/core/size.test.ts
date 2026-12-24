import { expect, it } from "vitest";
import { applyFix } from "./fixes";
import { completeSetup } from "./parse";
import { analyse } from "./rules";
import { sampleSetup } from "./sample";
import type { FlowNode, Workflow } from "./types";

/** Every second step calls another unlisted service that gets the client and carries on after an error. */
function long(n: number): Workflow {
  const nodes: FlowNode[] = [{ name: "F", type: "n8n-nodes-base.webhook", parameters: {} }];
  const connections: Workflow["connections"] = {};
  for (let i = 1; i < n; i++) {
    connections[nodes[i - 1].name] = { main: [[{ node: `s${i}`, type: "main", index: 0 }]] };
    nodes.push(i % 2
      ? { name: `s${i}`, type: "n8n-nodes-base.httpRequest", onError: "continueRegularOutput", parameters: { url: `https://t${i}.example/`, jsonBody: "={{ $json.body.Client }}{{ $json.x }}" } }
      : { name: `s${i}`, type: "n8n-nodes-base.set", parameters: { assignments: { assignments: [{ name: "x", value: "={{ $json.x }}{{ $json.body }}" }, { name: "body.Client", value: "={{ $('F').first().json.body.Client }}" }] } } });
  }
  return { name: "long", nodes, connections, settings: {} };
}

it("checks and repairs one problem of the longest workflow it accepts in seconds, not minutes", () => {
  const wf = long(200);
  const setup = completeSetup(wf, sampleSetup());
  const start = performance.now();
  const { findings } = analyse(wf, setup);
  // 100 tools given the client, and 99 of them with another outside tool behind them that an error would reach.
  expect(findings.filter((f) => f.severity === "stop")).toHaveLength(199);
  expect(applyFix(wf, findings.find((f) => f.rule === "leak")!, setup)).toBeNull();
  expect(performance.now() - start).toBeLessThan(5000);
});
