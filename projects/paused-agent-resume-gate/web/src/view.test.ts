import { describe, expect, it } from "vitest";
import type { Action, Run } from "./types";
import { cents, clock, grouped, headline, memberIds, money, readable } from "./view";

const a = (verdict: string, extra = {}) =>
  ({ id: 1, member: "LC-1", kind: "credit", verdict, needs_person: ["ask_person", "reapprove"].includes(verdict),
    attempt_at: null, receipt: null, ...extra }) as unknown as Action;
const run = (status: string, actions: Action[], wrong: unknown[] = []) =>
  ({ id: 1, status, actions, audit: { wrong, paid: 6, total_cents: 19470, over_cents: 0 } }) as unknown as Run;

describe("run view", () => {
  it("puts what needs a person first and leaves no action out", () => {
    const all = ["done", "send", "ask_person", "blocked", "closed", "wait", "adopt"].map((v) => a(v));
    const g = grouped(all);
    expect(g.map((x) => [x.key, x.items.length])).toEqual([["person", 1], ["worker", 2], ["waiting", 2], ["over", 2]]);
  });
  it("counts the calls nobody knows the outcome of", () => {
    const h = headline(run("interrupted", [a("look_up", { attempt_at: "t" }), a("ask_person", { attempt_at: "t" }),
      a("done", { attempt_at: "t", receipt: "r" })]));
    expect(h.title).toBe("The worker died with 2 calls in flight");
  });
  it("does not call a finished run clean when the called systems disagree", () => {
    expect(headline(run("finished", [])).tone).toBe("good");
    expect(headline(run("finished", [], [{ member: "LC-1", payments: [2790, 2790], should_cents: 2790 }])).tone).toBe("bad");
  });
  it("reads member numbers and dollars as people type them", () => {
    expect(memberIds("lc-1, LC-2\nLC-1  hs-9")).toEqual(["LC-1", "LC-2", "HS-9"]);
    expect(cents("$1,186.5")).toBe(118650);
    expect(cents("abc")).toBeNull();
    expect(cents("-4")).toBeNull();
    expect(readable("It changed (amount_cents: 2790 to 1800)")).toBe("It changed ($27.90 to $18.00)");
    expect(money(2790)).toBe("$27.90");
    expect(clock("2026-05-14T17:06")).toBe("14 May 17:06");
  });
});
