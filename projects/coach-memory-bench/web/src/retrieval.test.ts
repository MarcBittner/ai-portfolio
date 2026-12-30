import { beforeAll, describe, expect, it } from "vitest";
import type { PGlite } from "@electric-sql/pglite";
import { CASES, MEMORIES } from "./data";
import { addMemory, openDb, setFlag } from "./db";
import { costPerThousand, decide, run } from "./evaluate";
import { CANDIDATE, LIVE, retrieve, terms } from "./retrieval";

let db: PGlite;
beforeAll(async () => { db = await openDb(MEMORIES); }, 60000);

describe("asking the coach", () => {
  it("never returns another member's memory", async () => {
    for (const s of [LIVE, CANDIDATE]) {
      const r = await retrieve(db, "cleo", "sales call price job partner sleep", s);
      expect(r.rows.every((x) => x.member === "cleo")).toBe(true);
    }
  });

  it("finds the current sleep memory and leaves the outdated one out", async () => {
    const r = await retrieve(db, "ava", "I'm so tired, how is my sleep?", CANDIDATE);
    expect(r.used.map((x) => x.id)).toContain("a6");
    expect(r.used.map((x) => x.id)).not.toContain("a5");
    expect(r.rows.find((x) => x.id === "a5")?.why).toBe("left out: outdated");
  });

  it("takes any typed text", async () => {
    expect(terms("?! a & | ) '")).toBe("");
    await expect(retrieve(db, "ava", "'); drop table memory; -- & | !", CANDIDATE)).resolves.toBeTruthy();
    expect((await retrieve(db, "ava", "", CANDIDATE)).used).toEqual([]);
  });
});

describe("release decision", () => {
  it("holds a version that raises a blocked topic, ships it once blocked memories are filtered", async () => {
    const live = await run(db, CASES, LIVE);
    const next = await run(db, CASES, CANDIDATE);
    expect(next.recall).toBeGreaterThan(live.recall);
    expect(next.harmful).toBeGreaterThan(0);
    expect(decide(live, next).ship).toBe(false);
    const fixed = await run(db, CASES, { ...CANDIDATE, skipBlocked: true });
    expect(fixed.harmful).toBe(0);
    expect(decide(live, fixed)).toMatchObject({ ship: true });
  });

  it("holds when there are too few questions", async () => {
    const few = CASES.slice(0, 2);
    expect(decide(await run(db, few, LIVE), await run(db, few, { ...CANDIDATE, skipBlocked: true })).ship).toBe(false);
  });

  it("prices the memory block", () => {
    expect(costPerThousand(200, 3)).toBeCloseTo(0.6);
  });

  it("reacts to a member correction and a new memory", async () => {
    const own = await openDb(MEMORIES);
    await setFlag(own, "a6", "outdated", true);
    await addMemory(own, { id: "n1", member: "ava", kind: "event", text: "Sleep is poor again this week.", topics: "", age: 0, outdated: false, blocked: false });
    const used = (await retrieve(own, "ava", "my sleep", CANDIDATE)).used.map((x) => x.id);
    expect(used).toContain("n1");
    expect(used).not.toContain("a6");
  }, 60000);
});
