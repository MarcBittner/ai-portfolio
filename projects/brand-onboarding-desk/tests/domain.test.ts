import { describe, expect, it } from "vitest";
import { actions, cents, fromSearch, fromSocial, judge, type CampaignFacts } from "../src/domain.js";

const facts: CampaignFacts = {
  platform: "social", id: "S-1", name: "Test", status: "active", linkUrl: "https://x.example/p?utm_campaign=t", tagged: false,
  product: "Sheet set", stock: 10, spendCents: 100_00, newCustomers: 4, firstProfitCents: 200_00,
};

describe("platform shapes", () => {
  it("turns a decimal string and micros into the same cents", () => {
    const social = fromSocial({ campaign_id: "a", name: "n", date: "2026-01-01", spend: "12.3", destination_url: "u" });
    const search = fromSearch({ campaign: { id: "a", name: "n", finalUrl: "u" }, segments: { date: "2026-01-01" }, metrics: { costMicros: "12300000" } });
    expect([social.cents, search.cents]).toEqual([1230, 1230]);
  });
  it("rejects money it cannot read", () => expect(() => cents("12,30")).toThrow());
});

describe("verdicts", () => {
  it("keeps a campaign whose first orders pay for it", () => expect(judge(facts).verdict).toBe("keep"));
  it("flags cost per new customer above first-order profit", () => expect(judge({ ...facts, spendCents: 300_00 }).verdict).toBe("losing"));
  it("flags spend with no new customers", () => expect(judge({ ...facts, newCustomers: 0 }).verdict).toBe("losing"));
  it("does not judge an untracked link", () => expect(judge({ ...facts, linkUrl: "https://x.example/p", newCustomers: 0 }).verdict).toBe("untracked"));
  it("waits for orders after a tag is added", () => expect(judge({ ...facts, tagged: true, newCustomers: 0 }).verdict).toBe("waiting"));
  it("puts stock ahead of results", () => expect(judge({ ...facts, stock: 0 }).verdict).toBe("out-of-stock"));
  it("offers a win-back draft only until one exists", () => {
    expect(actions([], 3, false).map((a) => a.kind)).toEqual(["winback"]);
    expect(actions([], 3, true)).toEqual([]);
  });
});
