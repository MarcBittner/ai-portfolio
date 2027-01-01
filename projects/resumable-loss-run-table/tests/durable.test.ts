import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { library } from "../src/library.js";
import { Runner, type RunView } from "../src/runner.js";

const lib = library();
let runner: Runner;

beforeAll(async () => {
  runner = new Runner({ pace: 0 });
  await runner.setup();
});
afterAll(() => runner.close());

const tableOf = (v: RunView) => JSON.stringify(v.table!.rows);

describe("stopping and going on", () => {
  let whole: RunView;
  beforeAll(async () => {
    whole = await runner.finished(await runner.start("whole", 92));
  });

  it("builds the table in one go", () => {
    expect(whole.state).toBe("done");
    expect(whole.trace).toHaveLength(11);
    expect(whole.trace.every((s) => s.tries === 1)).toBe(true);
  });

  for (let n = 1; n <= 11; n++) {
    it(`killed while reading page ${n}: a new process reads that page again and no other`, async () => {
      const id = await runner.start(`in-${n}`, 92, { hold: `in:${n}` });
      await runner.held(id);
      expect((await runner.stop(id)).state).toBe("stopped");
      await runner.go(id);
      const done = await runner.finished(id);
      expect(tableOf(done)).toBe(tableOf(whole));
      expect(done.trace.map((s) => s.tries)).toEqual(lib.packet.map((_, i) => (i === n - 1 ? 2 : 1)));
      expect(done.lostCents).toBeGreaterThan(0);
      expect(done.cents).toBeCloseTo(whole.cents + done.lostCents, 6);
    });

    it(`killed after page ${n}: no page is read twice`, async () => {
      const id = await runner.start(`after-${n}`, 92, { hold: `after:${n}` });
      await runner.held(id);
      await runner.stop(id);
      await runner.go(id);
      const done = await runner.finished(id);
      expect(tableOf(done)).toBe(tableOf(whole));
      expect(done.trace.every((s) => s.tries === 1)).toBe(true);
      expect(done.trace.filter((s) => s.takenOver)).toHaveLength(n);
      expect(done.cents).toBeCloseTo(whole.cents, 6);
    });
  }

  it("hands the new worker the facts with page and line and the open pages, far smaller than the history", async () => {
    const id = await runner.start("packet", 92, { hold: "in:7" });
    await runner.held(id);
    await runner.stop(id);
    await runner.go(id);
    const p = (await runner.finished(id)).packet!;
    expect(p.open).toEqual([7, 8, 9, 10, 11]);
    expect(p.facts.every((f) => f.page >= 1 && f.page <= 6 && f.line > 0)).toBe(true);
    expect(p.tokens).toBeLessThan(p.historyTokens / 2);
  });

  it("goes on with one visitor's run and leaves the other one stopped and unseen", async () => {
    const a = await runner.start("ann", 92, { hold: "in:3" });
    await runner.held(a);
    await runner.stop(a);
    const b = await runner.start("ben", 92, { hold: "in:5" });
    await runner.held(b);
    await runner.stop(b);
    await runner.go(a);
    await runner.finished(a);
    expect((await runner.view(b, "ben"))!.state).toBe("stopped");
    expect(await runner.view(b, "ann")).toBeNull();
    await runner.reset("ann");
    expect(await runner.view(a, "ann")).toBeNull();
    expect((await runner.view(b, "ben"))!.state).toBe("stopped");
  });
});
