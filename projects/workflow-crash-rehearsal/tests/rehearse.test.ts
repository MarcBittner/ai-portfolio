import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { Rehearsal as R } from "../server/rehearse";
import { SAMPLE } from "../server/sample";
import { GUARDS, guards, SCENARIOS, type Guard, type Outcome } from "../server/types";

// Worker processes run the compiled files, so the tests drive those as well.
let r: R;
beforeAll(async () => {
  const { Rehearsal } = (await import("../dist/server/rehearse.js" as string)) as { Rehearsal: typeof R };
  r = await Rehearsal.open();
});
afterAll(() => r.close());

const all = async (g: ReturnType<typeof guards>) => {
  const out: Record<string, Outcome> = {};
  for (const s of SCENARIOS) out[`${s.step} ${s.fault}`] = await r.run(SAMPLE, s, g);
  return out;
};
const verdicts = (o: Record<string, Outcome>) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v.verdict]));

describe("nothing goes wrong", () => {
  it("both versions do the job", async () => {
    for (const on of [true, false]) {
      const o = await r.run(SAMPLE, null, guards(on));
      expect(o).toMatchObject({ verdict: "right", kills: 0, left: { posts: 1, proofs: 1, emails: 1, reviews: 1 } });
      expect(o.left.listing).toMatchObject({ phone: "414-555-0142", hours: SAMPLE.listing.hours });
    }
  });
});

describe("each failure at each step", () => {
  // Worked out by hand from the steps: read, approve, record, post, proof, email.
  // Without a journal a new worker repeats all steps before the one it died in.
  it("without guards", async () => {
    expect(verdicts(await all(guards(false)))).toEqual({
      "read down": "missing", "read cut": "missing", "read invents": "wrong", "read kill-after": "right",
      "approve kill-before": "right", "approve edited": "wrong",
      "record kill-before": "right", "record kill-after": "right", "record lost": "right", "record refused": "right",
      "post kill-before": "right", "post kill-after": "twice", "post lost": "twice", "post refused": "right",
      "proof kill-before": "twice", "proof kill-after": "twice", "proof lost": "twice", "proof refused": "right",
      "email kill-before": "twice", "email kill-after": "twice", "email lost": "twice", "email refused": "right",
    });
  });

  it("with all guards nothing is wrong, and what cannot be known goes to a person", async () => {
    const o = await all(guards(true));
    const asks = ["email kill-before", "email kill-after", "email lost"];
    for (const [k, v] of Object.entries(o)) expect([k, v.verdict]).toEqual([k, asks.includes(k) ? "asks" : "right"]);
    expect(o["proof kill-after"]).toMatchObject({ kills: 1, left: { proofs: 1 } });
    expect(o["approve edited"]!.left).toMatchObject({ reviews: 2, listing: { website: "www.corrected-by-a-colleague.example", phone: "414-555-0142" } });
    expect(o["approve kill-before"]!.left.reviews).toBe(1);
  });
});

describe("one guard off", () => {
  const broken: Record<Guard, [string, Outcome["verdict"]][]> = {
    journal: [["proof kill-after", "twice"], ["email kill-after", "twice"]],
    keys: [["post kill-after", "twice"], ["post lost", "twice"]],
    lookup: [["proof kill-after", "twice"], ["proof lost", "twice"]],
    ask: [["email kill-after", "twice"], ["email lost", "twice"]],
    check: [["read invents", "wrong"], ["read cut", "missing"], ["read down", "missing"]],
    version: [["approve edited", "wrong"]],
  };
  it.each(GUARDS)("%s is needed", async (g) => {
    for (const [name, verdict] of broken[g]) {
      const [step, fault] = name.split(" ");
      const s = SCENARIOS.find((x) => x.step === step && x.fault === fault)!;
      expect([name, (await r.run(SAMPLE, s, { ...guards(true), [g]: false })).verdict]).toEqual([name, verdict]);
    }
  });
});

it("a model that is down and a request no rule can read go to a person", async () => {
  const work = { ...SAMPLE, request: "Please make us sound friendlier, call us the neighborhood oven", changes: { offer: "the neighborhood oven" } };
  const o = await r.run(work, { step: "read", fault: "down" }, guards(true));
  expect(o).toMatchObject({ verdict: "asks", scenario: { step: "read" }, left: { posts: 0, proofs: 0, emails: 0 } });
});

it("two rehearsals at once do not mix", async () => {
  const other = { ...SAMPLE, listing: { ...SAMPLE.listing, name: "Elm Street Dental" } };
  const [a, b] = await Promise.all([
    r.run(SAMPLE, { step: "proof", fault: "kill-after" }, guards(true)),
    r.run(other, { step: "post", fault: "lost" }, guards(true)),
  ]);
  expect([a.verdict, a.left.listing.name, b.verdict, b.left.listing.name]).toEqual(["right", "Corner Oven Pizza", "right", "Elm Street Dental"]);
});

describe("a person decides about the email", () => {
  const at = (fault: string) => SCENARIOS.find((s) => s.step === "email" && s.fault === fault)!;
  it.each([
    ["kill-after", "sent", "right", 1],
    ["kill-before", "send", "right", 1],
    ["kill-after", "send", "twice", 2],
    ["kill-before", "sent", "missing", 0],
  ] as const)("%s, answer %s: %s", async (fault, decision, verdict, emails) => {
    const o = await r.run(SAMPLE, at(fault), guards(true), decision);
    expect(o).toMatchObject({ verdict, left: { posts: 1, proofs: 1, emails, reviews: 1 } });
  });
});

it("an editor sends back a reading by rule that misses part of the message", async () => {
  const work = { ...SAMPLE, request: `${SAMPLE.request} We close at 10pm on Fridays now.`, changes: { ...SAMPLE.changes, hours: "10pm on Fridays" } };
  const o = await r.run(work, { step: "read", fault: "cut" }, guards(true));
  expect(o).toMatchObject({ verdict: "asks", left: { posts: 0, proofs: 0, emails: 0 } });
  expect(o.why).toContain("sent it back");
});
