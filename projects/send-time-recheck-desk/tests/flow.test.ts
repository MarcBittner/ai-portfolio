import { beforeEach, describe, expect, it } from "vitest";
import { Campaign, Conflict } from "../src/server/campaign.js";
import { ProviderTimeout } from "../src/server/provider.js";

let c: Campaign;
beforeEach(() => { c = new Campaign(); });
const timeOut = () => expect(() => c.send()).toThrow(ProviderTimeout);
const row = (id: string) => c.view().rows.find((r) => r.id === id)!;

describe("campaign send", () => {
  it("shows what the 6 AM list would get wrong", () => {
    expect(c.view().counts).toMatchObject({ listed: 14, wrongIfSentAsListed: 7 });
    expect(c.recheck().counts).toMatchObject({ send: 8, hold: 6 });
    expect(row("M-1188").verdict).toMatchObject({ send: true, amountCents: 4000 });
  });

  it("marks everyone delivered when the provider answers", () => {
    c.provider.loseNextAfter = undefined;
    expect(c.send()).toMatchObject({ phase: "done", counts: { delivered: 8, secondTexts: 0 } });
  });

  it("leaves every message unknown when the provider times out", () => {
    timeOut();
    expect(c.view().phase).toBe("unconfirmed");
    expect(c.view().rows.filter((r) => r.delivery === "unknown")).toHaveLength(8);
    expect(c.provider.deliveries).toHaveLength(4);
  });

  it("refuses a second plain send while the outcome is unknown", () => {
    timeOut();
    expect(() => c.send()).toThrow(Conflict);
    expect(c.provider.deliveries).toHaveLength(4);
  });

  it("recovers: nobody is texted twice and a late STOP is honoured", () => {
    timeOut();
    const v = c.retry();
    const phones = c.provider.deliveries.map((d) => d.to);
    expect(new Set(phones).size).toBe(phones.length);
    expect(phones).toHaveLength(7);
    expect(v.phase).toBe("done");
    expect(v.counts).toMatchObject({ delivered: 7, secondTexts: 0 });
    expect(row("M-1307")).toMatchObject({ delivery: "none", verdict: { send: false, reason: "opted_out" } });
    expect(row("M-1150").delivery).toBe("delivered");
    expect(row("M-1150").note).toMatch(/cannot be recalled/);
    expect(v.blindResend).toEqual({ secondTexts: 4, alreadyRepaid: 1, toOptedOut: 1 });
  });

  it("renders each text from the balance at send time", () => {
    timeOut();
    expect(c.provider.deliveries.find((d) => d.to === row("M-1188").phone)!.body).toContain("$40.00");
  });

  it("refuses a retry with nothing to recover, and a resend once done", () => {
    expect(() => c.retry()).toThrow(Conflict);
    timeOut();
    c.retry();
    expect(() => c.send()).toThrow(Conflict);
    expect(() => c.retry()).toThrow(Conflict);
  });

  it("reset brings back the queued list", () => {
    timeOut();
    c.reset();
    expect(c.view()).toMatchObject({ phase: "queued", checked: false, blindResend: null });
    expect(c.provider.deliveries).toHaveLength(0);
  });
});
