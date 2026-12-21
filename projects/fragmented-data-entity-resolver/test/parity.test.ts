import { readFileSync } from "fs";
import { join } from "path";
import { entities, queue, recordsView, run, transfers, view } from "../lib/engine/engine";
import { runEval } from "../lib/engine/evaluate";
import { aiScorecard } from "../lib/engine/engine";
import { emptyState, type Kind } from "../lib/engine/types";
import { worldFromSeed } from "../lib/seed";

const golden = JSON.parse(readFileSync(join(__dirname, "../parity/golden.json"), "utf8"));
const clean = (v: unknown) => JSON.parse(JSON.stringify(v));

describe.each(["customer", "sports"] as Kind[])("same results as the Python version: %s", (kind) => {
  const w = worldFromSeed(kind);
  const g = golden[kind];
  const st = emptyState();

  it("lists the same records", () => {
    expect(clean(recordsView(w).map((r) => ("linker" in r ? r.raw : r)))).toEqual(g.records);
  });
  it("counts the same pairs", () => expect(clean(run(w, st))).toEqual(g.run));
  it("builds the same entities, with the same links in the same order", () => expect(clean(entities(w, st))).toEqual(g.entities));
  it("queues the same grey-zone pairs", () => expect(clean(queue(w, st))).toEqual(g.queue));
  it("scores the same", () => expect(clean({ ...runEval(w), live_proposals: aiScorecard(w, st) })).toEqual(g.eval));
  it("proposes the same offline", () => {
    const got = g.proposed_offline.map((x: { a: string; b: string }) => {
      const p = w.pairs.get(`${x.a}|${x.b}`)!;
      const s = emptyState();
      s.proposals.set(`${x.a}|${x.b}`, w.spec.heuristic(p));
      return view(w, s, p);
    });
    expect(clean(got)).toEqual(g.proposed_offline);
  });
  if (kind === "sports") it("lists the same transfers", () => expect(clean(transfers(w, st))).toEqual(g.transfers));
});
