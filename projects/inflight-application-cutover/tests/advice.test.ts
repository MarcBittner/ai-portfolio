import { describe, expect, it } from "vitest";
import { advise } from "../src/shared/advice";
import { oldApp, juniper, person } from "./fixtures";

const closes = "2027-01-29";

describe("move, let it finish, or hold", () => {
  // Two checks and a signer done in 3 days is 1 day per item. One item left: done on 13 Jan.
  it("lets a customer finish who is quicker on the old form", () => {
    const advice = advise(oldApp(), juniper, closes);
    expect(advice).toMatchObject({ verdict: "FINISH", leftOld: 1, leftNew: 3, extra: 2, doneBy: "2027-01-13" });
  });

  it("moves the same customer once the old form closes too soon", () => {
    expect(advise(oldApp(), juniper, "2027-01-15").verdict).toBe("FINISH");
    expect(advise(oldApp(), juniper, "2027-01-14").verdict).toBe("MOVE");
    expect(advise(oldApp(), juniper, "2027-01-14").reason).toContain("less than 2 days before");
    expect(advise(oldApp(), juniper, "2027-01-12").reason).toContain("too late");
  });

  it("moves a customer who is too slow to finish in time", () => {
    // One of four items done in 19 days: 3 items need 57 more days, to 10 Mar.
    const people = [person("a", { is_signer: true, check: null }), person("b", { check: null })];
    const advice = advise(oldApp({ people, started_on: "2026-12-20", last_active_on: "2027-01-08" }), juniper, closes);
    expect(advice).toMatchObject({ verdict: "MOVE", doneBy: "2027-03-10" });
  });

  it("does not count on a customer who has been away for more than 14 days", () => {
    const away = (last_active_on: string) => advise(oldApp({ started_on: "2026-12-20", last_active_on }), juniper, closes).verdict;
    expect(away("2026-12-29")).toBe("FINISH");
    expect(away("2026-12-28")).toBe("MOVE");
  });

  it("moves an application the old form would open on a check for another name", () => {
    const renamed = person("a", { is_signer: true });
    renamed.full_name = "New Name";
    const advice = advise(oldApp({ people: [renamed, person("b")] }), juniper, closes);
    expect(advice.verdict).toBe("MOVE");
    expect(advice.reason).toContain("Person a");
  });

  it("holds what a move would break", () => {
    expect(advise(oldApp({ entity_type: "TRUST" }), juniper, closes).verdict).toBe("HOLD");
    const declined = person("a", { is_signer: true });
    declined.check!.status = "DECLINED";
    expect(advise(oldApp({ people: [declined, person("b")] }), juniper, closes).verdict).toBe("HOLD");
    expect(advise(oldApp({ status: "SUBMITTED" }), juniper, closes).verdict).toBe("FINISH");
  });
});
