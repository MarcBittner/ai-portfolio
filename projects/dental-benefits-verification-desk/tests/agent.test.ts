import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { backoffMs, runVerification } from "../src/agent.js";
import { openDb, reset, type Db } from "../src/db.js";
import { decide } from "../src/model.js";
import { Conflict, writeBenefits } from "../src/pms.js";
import { toBreakdown } from "../src/breakdown.js";
import type { Queue } from "../src/queue.js";
import { list, replay, resend, resolve, start } from "../src/service.js";
import { parse271 } from "../src/x12.js";

let db: Db;
const idle: Queue = { kind: "test", publish: async () => {}, drain: async () => {} };
const offline = { baseUrl: "" };
const run = async (scenario: string, inject = false) => {
  const id = await start(db, idle, scenario, inject);
  return { id, out: await runVerification(db, id, offline) };
};

beforeAll(async () => { db = await openDb(); });
beforeEach(async () => { await reset(db); });
afterAll(async () => { await db.close(); });

describe("agent", () => {
  it.each([["clean", "verified"], ["missing-tooth", "review"], ["bad-math", "review"], ["member-id", "review"], ["terminated", "review"]])("%s ends %s", async (scenario, status) => {
    const { out } = await run(scenario);
    expect(out.status).toBe(status);
    expect((await list(db)).pms).toHaveLength(status === "verified" ? 1 : 0);
  });

  it("never writes a draft that misreads coinsurance", async () => {
    const { id, out } = await run("clean", true);
    expect(out.status).toBe("review");
    expect((await list(db)).pms).toHaveLength(0);
    expect((await replay(db, id)).verdict).toMatch(/^Our side/);
    await expect(resolve(db, id, { note: "looks fine" })).rejects.toThrow("contradicts the 271");
    await resend(db, idle, id);
    expect((await runVerification(db, id, offline)).status).toBe("verified");
  });

  it("retries a timeout only after the backoff", async () => {
    const now = Date.now();
    const id = await start(db, idle, "timeout");
    expect(await runVerification(db, id, offline, now)).toMatchObject({ status: "retry", retryInMs: backoffMs(1) });
    expect((await runVerification(db, id, offline, now + 1)).status).toBe("skipped");
    expect((await runVerification(db, id, offline, now + backoffMs(1))).status).toBe("verified");
  });

  it("hands an outage to a person after three attempts, and a resend finishes it", async () => {
    const now = Date.now();
    const id = await start(db, idle, "outage");
    const seen = [];
    for (let i = 0; i < 3; i++) seen.push((await runVerification(db, id, offline, now + i * 60_000)).status);
    expect(seen).toEqual(["retry", "retry", "review"]);
    await resend(db, idle, id);
    expect((await runVerification(db, id, offline)).status).toBe("verified");
  });

  it("runs a delivered message once", async () => {
    const { id } = await run("clean");
    expect((await runVerification(db, id, offline)).status).toBe("skipped");
    expect((await list(db)).pms[0]!.version).toBe(1);
  });

  it("needs a note to resolve, resolves once, and refuses a stale write", async () => {
    const { id } = await run("bad-math");
    await expect(resolve(db, id, { note: " " })).rejects.toThrow("note is required");
    await resolve(db, id, { note: "Called payer", values: { annualRemaining: 750 } });
    expect((await list(db)).pms[0]!.breakdown.annualRemaining).toBe(750);
    await expect(resolve(db, id, { note: "again" })).rejects.toThrow(Conflict);
    await expect(writeBenefits(db, "PT-104", toBreakdown(parse271("")), id - 1, "agent", null)).rejects.toThrow(Conflict);
  });
});

describe("model decision", () => {
  const says = (tool: string) => ({ baseUrl: "http://model", fetcher: (async () => new Response(JSON.stringify({ x_label: "m", choices: [{ message: { content: JSON.stringify({ tool, reason: "r" }) } }] }))) as typeof fetch });

  it("cannot write past a failed check", async () => {
    const d = await decide([{ rule: "x", detail: "bad", source: "payer data" }], [], says("write_to_pms"));
    expect(d.tool).toBe("escalate_to_person");
    expect(d.by).toContain("overrode");
  });

  it("can always stop for a person", async () => {
    expect((await decide([], [], says("escalate_to_person"))).tool).toBe("escalate_to_person");
  });
});
