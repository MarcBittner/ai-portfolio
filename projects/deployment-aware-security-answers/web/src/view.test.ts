import { describe, expect, it } from "vitest";
import type { Customer, Fit } from "./types";
import { headline, nextStep, status } from "./view";

const fit = (model: string, name: string, weeks: number, bad = false): Fit =>
  ({ model, name, weeks, fails: bad ? [{ rule: "r", because: "b" }] : [] });

const base: Customer = {
  id: "h", name: "Harrow", kind: "", model: "Customer cloud", model_id: "cloud", review: "Fri 5 Mar", review_name: "",
  review_passed: false, total: 12, blocked: 0, untrue: 0, recall: 0, ready: 0, waiting: 0, sent: 0, late: 0, fails: [],
  rules: [], fit: [], questions: [], letters: [],
};
const c = (over: Partial<Customer>): Customer => ({ ...base, ...over });

describe("the next step", () => {
  it("fixes drafts before anything is sent", () => {
    const x = c({ blocked: 8, untrue: 7, ready: 4 });
    expect(nextStep(x)?.label).toBe("Fix all 8");
    expect(nextStep(x)?.why).toContain("7 drafts were written for another deployment and 1 draft has no valid evidence.");
    expect(headline(x)).toBe("7 of 12 standard answers are untrue for Harrow");
  });
  it("settles the deployment first, with the quickest one that passes", () => {
    const x = c({
      recall: 0, ready: 9, fails: [{ rule: "No outbound", because: "b" }],
      fit: [fit("saas", "SaaS", 2, true), fit("airgap", "Air-gapped", 14), fit("onprem", "On-premises", 9)],
    });
    expect(nextStep(x)).toMatchObject({ label: "Move to On-premises", path: "move", body: { model: "onprem" } });
  });
  it("sends what is ready", () => expect(nextStep(c({ ready: 9, waiting: 3 }))?.label).toBe("Send 9 answers"));
  it("offers no move when no deployment passes", () => {
    expect(nextStep(c({ fails: [{ rule: "a", because: "b" }], fit: [fit("saas", "SaaS", 2, true)] }))).toBeNull();
  });
  it("corrects what was sent before sending more", () => {
    expect(nextStep(c({ recall: 3, sent: 6, ready: 2, blocked: 1 }))?.label).toBe("Send corrections");
  });
  it("offers a rule that is not in force yet only when the answers are out", () => {
    const rules = [{ id: "no_outbound", text: "Nothing leaves", by: "CISO", on: false }];
    expect(nextStep(c({ rules, ready: 1 }))?.path).toBe("send");
    expect(nextStep(c({ rules, waiting: 3 }))).toMatchObject({ path: "rule", body: { rule: "no_outbound", on: true } });
  });
  it("has nothing left when all is sent", () => expect(nextStep(c({ sent: 12 }))).toBeNull());
});

describe("the customer strip", () => {
  it("names the worst thing first", () => {
    expect(status(c({ recall: 2, blocked: 3 })).text).toBe("2 sent answers now untrue");
    expect(status(c({ blocked: 1, late: 1 })).text).toBe("1 draft cannot go out");
    expect(status(c({ late: 1, ready: 2 })).tone).toBe("bad");
    expect(status(c({ sent: 12 }))).toEqual({ text: "All answered", tone: "good" });
  });
});
