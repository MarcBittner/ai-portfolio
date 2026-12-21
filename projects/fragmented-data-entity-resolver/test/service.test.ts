import { byDecision, entities } from "../lib/engine/engine";
import { REVIEW, type Kind, type World } from "../lib/engine/types";
import { memoryStore } from "./memory-store";
import { decide, HttpError, parseKind, parsePair, propose, read, status } from "../lib/service";
import { worldFromSeed } from "../lib/seed";
import config from "../next.config";

const customer = worldFromSeed("customer");
const sports = worldFromSeed("sports");

const fail = async (p: Promise<unknown>) => (await p.then(() => null, (e: unknown) => e)) as HttpError;

describe("review flow", () => {
  it("proposes, decides, audits and merges the entity", async () => {
    const store = memoryStore();
    const q = read.queue(customer, await store.load("customer"));
    expect(q.length).toBeGreaterThan(0);
    expect(q.every((x) => x.decision === null)).toBe(true);
    const { a, b } = q[0];
    const before = read.run(customer, await store.load("customer")).entities;
    const pr = await propose(customer, store, "customer", "v1", a, b);
    expect(pr.proposal_live).toBe(true);
    expect(["merge", "no_merge", "unsure"]).toContain(pr.proposal.verdict);
    const d = await decide(customer, store, "customer", a, b, "merge");
    expect(d.decision).toBe("merge");
    const st = await store.load("customer");
    expect(st.audit.at(-1)).toMatchObject({ pair: [a, b], verdict: "merge" });
    expect(read.run(customer, st).entities).toBe(before - 1);
    expect(read.eval(customer, st).live_proposals.asked).toBe(1);
    expect(entities(customer, st).some((e) => e.links.some((l) => l.via === "reviewer"))).toBe(true);
  });

  it("records whether the reviewer overrode the proposal", async () => {
    const store = memoryStore();
    const p = byDecision(customer, REVIEW)[0];
    const prop = (await propose(customer, store, "customer", "v1", p.a, p.b)).proposal.verdict;
    const other = prop === "merge" ? "no_merge" : "merge";
    await decide(customer, store, "customer", p.a, p.b, other);
    expect((await store.load("customer")).audit[0].overrode_proposal).toBe(prop === "unsure" ? false : true);
  });

  it("refuses a pair that is not in the grey zone and a bad verdict", async () => {
    const store = memoryStore();
    const clear = [...customer.pairs.values()].find((p) => p.decision === "merge")!;
    expect((await fail(propose(customer, store, "customer", "v1", clear.a, clear.b))).status).toBe(404);
    const q = read.queue(customer, await store.load("customer"))[0];
    expect((await fail(decide(customer, store, "customer", q.a, q.b, "bogus"))).status).toBe(422);
    expect((await fail(decide(customer, store, "customer", q.a, q.b, "bogus"))).message).toMatch(/merge or no_merge/);
  });

  it("accepts the pair in either order", async () => {
    const store = memoryStore();
    const q = read.queue(customer, await store.load("customer"))[0];
    const d = await decide(customer, store, "customer", q.b, q.a, "no_merge");
    expect([d.a, d.b]).toEqual([q.a, q.b]);
  });

  it("stops recording decisions when the audit log is full", async () => {
    const store = memoryStore();
    const q = read.queue(customer, await store.load("customer"))[0];
    for (let i = 0; i < 500; i++) await decide(customer, store, "customer", q.a, q.b, "merge");
    expect((await fail(decide(customer, store, "customer", q.a, q.b, "merge"))).status).toBe(409);
  });

  it("starts again after a reset", async () => {
    const store = memoryStore();
    const q = read.queue(customer, await store.load("customer"))[0];
    await decide(customer, store, "customer", q.a, q.b, "merge");
    await store.reset("customer");
    const st = await store.load("customer");
    expect(st.audit).toEqual([]);
    expect(read.queue(customer, st).every((x) => x.decision === null)).toBe(true);
  });
});

describe("two data sets", () => {
  const worlds: Record<Kind, World> = { sports, customer };

  it("opens on college transfers and keeps the two apart", async () => {
    expect(Object.keys(read.run(worlds[parseKind(null)], await memoryStore().load("sports")).sources)).toEqual(["portal", "roster", "juco"]);
    expect(Object.keys(read.run(worlds[parseKind("customer")], await memoryStore().load("customer")).sources)).toEqual(["crm", "billing", "support"]);
    const store = memoryStore();
    const q = read.queue(sports, await store.load("sports"))[0];
    await decide(sports, store, "sports", q.a, q.b, "merge");
    expect((await store.load("sports")).audit.length).toBe(1);
    expect((await store.load("customer")).audit.length).toBe(0);
  });

  it("refuses an unknown data set and a body without a pair", () => {
    expect(() => parseKind("other")).toThrow(HttpError);
    expect(() => parseKind("")).toThrow(HttpError);
    expect(() => parsePair({ a: "x" })).toThrow(HttpError);
    expect(() => parsePair(null)).toThrow(HttpError);
  });

  it("serves the raw listings with feet and inches for transfers and the linker view for customers", () => {
    const s = read.records(sports) as unknown as { raw: { height: string } }[];
    expect(s[0].raw.height).toMatch(/^(\d+-\d+)?$/);
    const c = read.records(customer) as unknown as { linker: object }[];
    expect(c[0].linker).toHaveProperty("name_bits");
  });
});

describe("page headers", () => {
  it("denies framing and limits where content loads from", async () => {
    const h = (await config.headers!())[0].headers;
    expect(h).toContainEqual({ key: "X-Frame-Options", value: "DENY" });
    expect(h.find((x) => x.key === "Content-Security-Policy")!.value).toContain("default-src 'self'");
  });

  it("names the rule-based proposer when no model is configured", () => {
    delete process.env.ANTHROPIC_API_KEY;
    delete process.env.LLM_GATEWAY_URL;
    expect(status().proposer).toBe("offline rule-based proposer");
  });
});
