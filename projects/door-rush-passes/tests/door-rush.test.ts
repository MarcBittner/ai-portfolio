import { beforeAll, describe, expect, it } from "vitest";
import { record } from "../lib/door";
import { db } from "../lib/db";
import { newKeyPair, readPass, signPass } from "../lib/pass";
import { buy, openNight, rush } from "../lib/sales";

describe("signed passes", () => {
  it("verify with the public key only and reject tampering", async () => {
    const keys = await newKeyPair();
    const token = await signPass({ id: "a1", night: "n", guest: "g", kind: "k" }, keys.privateKey);
    expect((await readPass(token, keys.publicKey))?.id).toBe("a1");
    const [, sig] = token.split(".");
    const forged = `${btoa(JSON.stringify({ id: "zz", night: "n", guest: "g", kind: "k" }))}.${sig}`;
    expect(await readPass(forged, keys.publicKey)).toBeNull();
  });
});

describe.skipIf(!process.env.DATABASE_URL)("against PostgreSQL", () => {
  beforeAll(async () => void (await db()));

  it("never oversells or double charges under a burst with retries", async () => {
    const r = await rush("safe");
    expect(r).toMatchObject({ passes: 120, oversold: 0, chargedTwice: 0, requests: 500 });
    expect(r.repeats).toBeGreaterThan(0);
  });

  it("shows the shortcut overselling", async () => {
    const r = await rush("naive");
    expect(r.oversold).toBeGreaterThan(0);
    expect(r.chargedTwice).toBeGreaterThan(0);
  });

  it("returns the same pass for the same key", async () => {
    const night = `web-repeat-${Date.now()}`;
    await openNight(night, 1);
    const [a, b] = await Promise.all([buy(night, "k", "You"), buy(night, "k", "You")]);
    expect([a.status, b.status].sort()).toEqual(["repeat", "sold"]);
    expect((await buy(night, "other", "You")).status).toBe("sold_out");
  });

  it("flags a pass synced late from a second door", async () => {
    const night = `web-doors-${Date.now()}`;
    await openNight(night, 5);
    const sale = await buy(night, "k", "You");
    if (sale.status === "sold_out") throw new Error("no pass");
    const scan = (door: string, offline: boolean) => ({ token: sale.token, door, offline, scannedAt: new Date().toISOString() });
    expect((await record(night, [scan("Side door", false)]))[0].result).toBe("admitted");
    expect((await record(night, [scan("Front door", true)]))[0]).toMatchObject({ result: "two_doors", other: "Side door" });
    expect((await record(night, [scan("Side door", false)]))[0].result).toBe("two_doors");
    expect((await record("web-another-night", [scan("Side door", false)]))[0].result).toBe("fake");
  });
});
