import { describe, expect, it } from "vitest";
import { bits, makePlan, merge, survey, tryReply } from "./engine.ts";
import { replies, sample } from "./sample.ts";
import type { Branch, Workspace } from "./types.ts";

const at = (ws: Workspace, ...ids: string[]) => ids.reduce((m, id) => m | (1 << ws.branches.findIndex((b) => b.id === id)), 0);
const names = (ws: Workspace, mask: number) => bits(mask).map((i) => ws.branches[i].id).sort();

// Small code base for cases worked out by hand: three switches, and rules about their combinations.
const proof = (id: string) => `import { on } from "./${id}";\ncheck("${id} is on", () => same(on, true, "${id}"));`;
const small = (ids: string[], rules: string): Workspace => ({
  base: Object.fromEntries(ids.map((id) => [`${id}.ts`, "export const on: boolean = false;\n"])),
  read: {},
  rules: ids.map((id) => `import { on as ${id} } from "./${id}";`).join("\n") + "\n" + rules,
  branches: ids.map((id): Branch => ({ id, name: id, ticket: "", version: 1, files: { [`${id}.ts`]: "export const on: boolean = true;\n" }, checks: proof(id) })),
});

describe("the sample, worked out by hand", () => {
  const ws = sample();
  const s = survey(ws);

  it("each branch passes its own checks and the team's rules when it is alone", () => {
    expect(s.baseReds).toEqual([]);
    expect(s.faults.filter((f) => f?.kind === "red")).toEqual([]);
  });

  it("finds the three pairs and the group of three, and nothing else", () => {
    expect(s.clashes.map((c) => names(ws, c.mask)).sort()).toEqual([
      ["coupon", "pause", "price-test"], ["funnel", "thyroid"], ["pause", "refill-early"], ["price-test", "same-group"]].sort());
  });

  it("the three together sell below cost: 149 - 40 - 30 = 79, while each pair stays above 95", () => {
    const three = s.clashes.find((c) => bits(c.mask).length === 3)!;
    expect(three.reds[0].why).toContain("sells for $79");
    for (const pair of [["price-test", "coupon"], ["price-test", "pause"], ["pause", "coupon"]])
      expect(s.runs.get(at(ws, ...pair))!.reds).toEqual([]);
  });

  it("a branch whose check also passes without it has proved nothing", () => {
    expect(s.faults.map((f, i) => f && [ws.branches[i].id, f.kind]).filter(Boolean)).toEqual([["retry", "proof"]]);
  });

  it("four of the seven can go today, six sets do, and no set of five passes", () => {
    const p = makePlan(ws, s, 0);
    expect(bits(p.mask).length).toBe(4);
    expect(p.equal).toBe(6);
    expect([...s.runs].filter(([m, r]) => bits(m).length >= 5 && !r.reds.length)).toEqual([]);
  });

  it("price test and pause marked as must cost the coupon as well", () => {
    const p = makePlan(ws, s, at(ws, "price-test", "pause"));
    expect(bits(p.mask).length).toBe(3);
    expect(p.mask & at(ws, "coupon", "same-group", "refill-early")).toBe(0);
  });

  it("two branches that clash cannot both be a must", () => {
    expect(makePlan(ws, s, at(ws, "price-test", "same-group")).possible).toBe(false);
  });

  it("the merge order keeps main green after each merge", () => {
    const p = makePlan(ws, s, 0);
    let m = 0;
    for (const i of p.order!) { m |= 1 << i; expect(s.runs.get(m)!.reds).toEqual([]); }
    expect(m).toBe(p.mask);
  });

  it("the stored replies: a wrong one is refused, the last one is accepted, whatever else is going", () => {
    for (const b of ws.branches) {
      const i = ws.branches.indexOf(b);
      const greens = [...s.runs].filter(([m, r]) => !r.reds.length && !(m & (1 << i)) && s.clashes.some((c) => c.mask & (1 << i) && !((c.mask & ~(1 << i)) & ~m)));
      const list = replies(b.id);
      for (const [with_] of b.id === "retry" ? [[0]] : greens) {
        const got = list.map((r) => tryReply(ws, b.id, r, with_));
        expect(got.at(-1), `${b.id} with ${names(ws, with_)}`).toMatchObject({ ok: true });
        expect(got.slice(0, -1).every((v) => !v.ok), `${b.id} first reply with ${names(ws, with_)}`).toBe(true);
      }
    }
  });

  it("the reply that undoes the feature is refused by the branch's own check", () => {
    const v = tryReply(ws, "same-group", replies("same-group")[0], at(ws, "price-test"));
    expect(v).toMatchObject({ ok: false, reds: [{ owner: "same-group" }] });
  });

  it("the first retry reply brings a check that can fail, and that check finds the double charge", () => {
    const v = tryReply(ws, "retry", replies("retry")[0], 0);
    expect(v.ok).toBe(false);
    if (!v.ok) expect(v.reds[0].why).toContain("charged 2 times");
  });

  it("with each branch repaired, all eight go together", () => {
    const done = { ...ws, branches: ws.branches.map((b) => {
      const v = tryReply(ws, b.id, replies(b.id).at(-1)!, 0);
      if (!v.ok) throw new Error(b.id + v.reason);
      return v.branch;
    }) };
    expect(bits(makePlan(done, survey(done), 0).mask).length).toBe(8);
  });
});

describe("small cases", () => {
  it("the headline counts all branches together, the one that proves nothing too", () => {
    const ws = small(["a", "b"], `check("ab", () => { if (a && b) fail("ab"); });`);
    ws.branches[1].checks = `check("empty", () => {});`;
    const s = survey(ws);
    expect(s.faults[1]).toMatchObject({ kind: "proof" });
    expect(s.together.reds.map((r) => r.check)).toEqual(["ab"]);
  });

  it("a merge queue also lands a green branch that proves nothing", () => {
    const ws = small(["a", "b"], "");
    ws.branches[1].checks = `check("empty", () => {});`;
    expect(names(ws, survey(ws).queue)).toEqual(["a", "b"]);
  });

  it("checks that cannot start without the change are told apart from checks that fail", () => {
    const ws = small(["a"], "");
    expect(survey(ws).proofs[0]).toEqual({ red: 1, all: 1, starts: true });
    ws.branches[0].files["new.ts"] = "export const x = 1;\n";
    ws.branches[0].checks = `import { x } from "./new"; check("x", () => same(x, 1)); check("y", () => {});`;
    expect(survey(ws).proofs[0].starts).toBe(false);
  });

  it("a reply is also judged beside the branches its order names, when they are not going", () => {
    const ws = small(["a", "b", "c"], `check("ab", () => { if (a && b) fail("x"); });\ncheck("ac", () => { if (a && c) fail("x"); });`);
    const same_ = { files: { "a.ts": "export const on: boolean = true; // tried\n" } };
    expect(tryReply(ws, "a", same_, 0)).toMatchObject({ ok: true });
    expect(tryReply(ws, "a", same_, 0, [3])).toMatchObject({ ok: false, reason: expect.stringContaining("the order names") });
  });

  it("a second clash hidden behind the first is still found", () => {
    const ws = small(["a", "b", "c"], `check("ab", () => { if (a && b) fail("ab"); });\ncheck("abc", () => { if (a && b && c) fail("abc"); });`);
    expect(survey(ws).clashes.map((c) => [names(ws, c.mask).join(""), c.reds.map((r) => r.check).join()])).toEqual([["ab", "ab"], ["abc", "abc"]]);
  });

  it("a branch that needs another one is merged after it", () => {
    const ws = small(["a", "b"], "");
    ws.rules += `check("a needs b", () => { if (a && !b) fail("a without b"); });`;
    const s = survey(ws);
    expect(s.faults[0]).toMatchObject({ kind: "red" });
    ws.rules = ws.rules.replace("a && !b", "false");
    expect(makePlan(ws, survey(ws), 0).mask).toBe(3);
  });

  it("two edits of one line are a clash that git itself reports", () => {
    const ws = small(["a", "b"], "");
    ws.branches[1].files = { "a.ts": "export const on: boolean = !false;\n" };
    ws.branches[1].checks = proof("a");
    const s = survey(ws);
    expect(s.clashes[0].reds[0]).toMatchObject({ owner: "git" });
    expect(s.clashes[0].reds[0].why).toContain("a.ts");
  });

  it("changes in different places of one file merge", () => {
    const base = { "f.ts": "1\n2\n3\n4\n5\n" };
    const b = (text: string): Branch => ({ id: text, name: "", ticket: "", version: 1, checks: "", files: { "f.ts": text } });
    expect(merge(base, [b("0\n2\n3\n4\n5\n"), b("1\n2\n3\n4\n6\n")])).toEqual({ files: { "f.ts": "0\n2\n3\n4\n6\n" }, conflict: null });
  });

  it("a rule that is red before any branch stops the plan", () => {
    const s = survey(small(["a"], `check("never", () => fail("already broken"));`));
    expect(s.baseReds[0].why).toBe("already broken");
  });

  it("a syntax error, a missing file and an async check are red with a reason", () => {
    const ws = small(["a", "b", "c"], "");
    ws.branches[0].files["a.ts"] = "export const on = (;";
    ws.branches[1].checks = `import { x } from "./nowhere"; check("b", () => same(x, 1));`;
    ws.branches[2].checks = `check("c", async () => { throw new Error("late"); });`;
    const s = survey(ws);
    expect(s.faults.map((f) => f?.kind)).toEqual(["red", "red", "red"]);
    const why = s.faults.map((f) => (f as { reds: { why: string }[] }).reds.map((r) => r.why).join());
    expect(why[0]).toContain("a.ts"); expect(why[1]).toContain("nowhere"); expect(why[2]).toContain("async");
  });

  it("a queue in order of arrival keeps the early one and refuses the late one", () => {
    const ws = small(["a", "b", "c"], `check("ab", () => { if (a && b) fail("x"); });\ncheck("ac", () => { if (a && c) fail("x"); });`);
    const s = survey(ws);
    expect(names(ws, s.queue)).toEqual(["a"]);
    expect(names(ws, makePlan(ws, s, 0).mask)).toEqual(["b", "c"]);
  });

  it("a reply may not touch the rules, nor the checks of its own ticket", () => {
    const ws = small(["a", "b"], `check("ab", () => { if (a && b) fail("x"); });`);
    const files = { "a.ts": "export const on: boolean = false;\n" };
    expect(tryReply(ws, "a", { files: { "rules.ts": "" } }, 2)).toMatchObject({ ok: false, reason: expect.stringContaining("rules.ts") });
    expect(tryReply(ws, "a", { files, checks: "check('x', () => {})" }, 2)).toMatchObject({ ok: false, reason: expect.stringContaining("own checks") });
    expect(tryReply(ws, "a", { files }, 2)).toMatchObject({ ok: false });
  });
});
