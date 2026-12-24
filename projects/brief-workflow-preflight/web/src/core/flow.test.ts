import { describe, expect, it } from "vitest";
import { dryRun, type RunOptions } from "./dryrun";
import { applyFix, fixable } from "./fixes";
import { analyse, briefThatShows, wasReached } from "./rules";
import { sampleBrief, sampleSetup, sampleWorkflow } from "./sample";
import type { Workflow } from "./types";

const echo = async (prompt: string) => ({ text: `Draft from: ${prompt}`, source: "echo" });
const run = (wf: Workflow, over: Partial<RunOptions> = {}, brief = {}) =>
  dryRun({ wf, setup: sampleSetup(), brief: { ...sampleBrief(), ...brief }, answer: "yes", ask: echo, ...over });
const stops = (wf: Workflow) => analyse(wf, sampleSetup()).findings.filter((f) => f.severity === "stop");

function fixAll(order: string[]): Workflow {
  let wf = sampleWorkflow();
  for (const id of order) wf = applyFix(wf, analyse(wf, sampleSetup()).findings.find((f) => f.id === id)!, sampleSetup())!;
  return wf;
}
function permutations<T>(xs: T[]): T[][] {
  return xs.length < 2 ? [xs] : xs.flatMap((x, i) => permutations([...xs.slice(0, i), ...xs.slice(i + 1)]).map((p) => [x, ...p]));
}

const IDS = [
  "leak:Quick drafter:api.quickdraft.example",
  "review:Email rush ideas:Quick drafter",
  "review:Email the ideas:Studio writer",
  "silent:Quick drafter",
  "wall:Past work library",
];
const RUSH = { Turnaround: "Rush" };

describe("the sample workflow", () => {
  it("has exactly the five problems worked out by hand", () => {
    expect(stops(sampleWorkflow()).map((f) => f.id).sort()).toEqual(IDS);
    const leak = stops(sampleWorkflow()).find((f) => f.rule === "leak")!;
    expect(leak.fields.sort()).toEqual(["Client", "Media budget", "Product name"]);
    expect(leak.when).toEqual([{ node: "Rush job?", output: 0 }]);
  });

  it("looks healthy in a normal test: it finishes and one email goes out", async () => {
    const r = await run(sampleWorkflow());
    expect(r.end).toBe("finished");
    expect(r.emails).toHaveLength(1);
    expect(r.steps.map((s) => s.node)).not.toContain("Quick drafter");
  });

  it("leaks on the brief the check worked out", async () => {
    const wf = sampleWorkflow();
    const leak = stops(wf).find((f) => f.rule === "leak")!;
    const brief = briefThatShows(wf, sampleSetup(), leak, sampleBrief())!;
    expect(brief.Turnaround).toBe("Rush");
    const r = await run(wf, {}, brief);
    const step = r.steps.find((s) => s.node === "Quick drafter")!;
    expect(step.sent).toContain("Moonrise Oolong");
    expect(step.exposed.map((e) => e.what)).toEqual(expect.arrayContaining(["Product name", "Media budget", "Client"]));
  });

  it("puts another client's line in the email to this client", async () => {
    const r = await run(sampleWorkflow());
    expect(r.emails[0].body).toContain("Every cup finds its way home");
    expect(r.emails[0].exposed.map((e) => e.what)).toContain("Golden Kettle Tea");
  });

  it("counts only the three problems on the rush route as never reached", async () => {
    const ran = new Set((await run(sampleWorkflow())).steps.map((s) => s.node));
    expect(stops(sampleWorkflow()).filter((f) => !wasReached(f, ran)).map((f) => f.rule).sort()).toEqual(["leak", "review", "silent"]);
  });

  it("does not take two common words in a draft for another client's work", async () => {
    const write = (text: string) => ({ ask: async () => ({ text, source: "x" }) });
    expect((await run(sampleWorkflow(), write("Meet at the reunion table"))).emails[0].exposed).toEqual([]);
    expect((await run(sampleWorkflow(), write("As Golden Kettle Tea did"))).emails[0].exposed).toHaveLength(1);
  });

  it("emails the client even when the account lead says no", async () => {
    expect((await run(sampleWorkflow(), { answer: "no" })).emails).toHaveLength(1);
  });

  it("emails an empty draft when the quick drafter's key has expired", async () => {
    const r = await run(sampleWorkflow(), { breakNode: "Quick drafter", breakMode: "key-expired" }, RUSH);
    expect(r.end).toBe("finished");
    expect(r.emails[0].body.trim()).toBe("Hello,\n\nHere are the first ideas:");
    expect(r.emails[0].flags).toContain("The draft is empty.");
  });
});

describe("the fixes", () => {
  it("clear every problem in any order, and the result still works", async () => {
    for (const order of permutations(IDS)) {
      const wf = fixAll(order);
      expect(stops(wf).map((f) => f.id), order.join(" > ")).toEqual([]);
      for (const brief of [{}, RUSH]) {
        const r = await run(wf, {}, brief);
        expect(r.end).toBe("finished");
        expect(r.steps.flatMap((s) => s.exposed)).toEqual([]);
        expect(r.emails).toHaveLength(1);
        expect(r.emails[0].flags).toEqual([]);
        expect(r.emails[0].body).toContain("Moonrise Oolong");
        expect(r.emails[0].body).toContain("Pour one for the people who raised you");
      }
    }
  }, 60_000);

  const fixed = fixAll(IDS);
  it("keep the hidden values out of the free tool and put them back afterwards", async () => {
    const step = (await run(fixed, {}, RUSH)).steps.find((s) => s.node === "Quick drafter")!;
    expect(step.sent).toContain("[Product name]");
    expect(step.sent).not.toContain("Moonrise");
    expect(step.sent).not.toContain("640,000");
  });
  it("send nothing when the account lead says no or does not answer", async () => {
    for (const brief of [{}, RUSH]) {
      expect((await run(fixed, { answer: "no" }, brief)).emails).toEqual([]);
      const silent = await run(fixed, { answer: "none" }, brief);
      expect(silent.emails).toEqual([]);
      expect(silent.end).toBe("waiting");
    }
  });
  it("recover from one timeout, and stop when the key has expired", async () => {
    const once = await run(fixed, { breakNode: "Quick drafter", breakMode: "timeout-once" }, RUSH);
    expect(once.end).toBe("finished");
    expect(once.steps.find((s) => s.node === "Quick drafter")!.attempts).toBe(2);
    const dead = await run(fixed, { breakNode: "Quick drafter", breakMode: "key-expired" }, RUSH);
    expect(dead.end).toBe("stopped");
    expect(dead.emails).toEqual([]);
  });
  it("still produce a draft for a client with no past work", async () => {
    const r = await run(fixed, {}, { Client: "Brand New Client" });
    expect(r.emails).toHaveLength(1);
    expect(r.steps.flatMap((s) => s.exposed)).toEqual([]);
  });
  it("leave the original untouched", () => {
    const wf = sampleWorkflow();
    applyFix(wf, stops(wf)[0], sampleSetup());
    expect(wf).toEqual(sampleWorkflow());
  });
  it("are not offered when hiding the value would not work", () => {
    const wf = sampleWorkflow();
    const prep = wf.nodes.find((x) => x.name === "Write the prompt")!;
    const a = (prep.parameters.assignments as { assignments: { value: string }[] }).assignments[0];
    a.value = a.value.replace("json['Product name']", "json['Product name'].toUpperCase()");
    const leak = stops(wf).find((f) => f.rule === "leak")!;
    expect(fixable(wf, leak, sampleSetup())).toBe(false);
  });
});
