import { describe, expect, it } from "vitest";
import { type Paper, review, workdaysBetween } from "./review";
import { DEFAULT_SETTINGS } from "./sampling";

const S = DEFAULT_SETTINGS;
/** Ten leavers over 273 days is 13 a year: a weekly control, five items to test. */
const day = (i: number) => `2026-0${1 + (i % 9)}-05`;
const ids = Array.from({ length: 10 }, (_, i) => `u${i}`);
const list = (keys: string[]) => "employee_id,left_on\n" + keys.map((k) => `${k},${day(+k.slice(1))}`).join("\n");
const picked = ["u1", "u3", "u5", "u7", "u8"];
const ev = (over: Record<string, string> = {}, keys = picked) =>
  "employee_id,disabled_on,last_login\n" + keys.map((k) => over[k] ?? `${k},${day(+k.slice(1))},`).join("\n");
const sheet = (over: Record<string, string> = {}, keys = picked) =>
  "employee_id,result,note\n" + keys.map((k) => over[k] ?? `${k},pass,`).join("\n");

function paper(p: Partial<Paper> = {}, files: Partial<Paper["files"]> = {}): Paper {
  return { id: "t", ref: "T-1", title: "Leavers", system: "ERP", program: "leavers", preparer: "Associate A", risk: "normal",
    periodStart: "2026-01-01", periodEnd: "2026-09-30", extractedOn: "2026-10-01", limitDays: 1, conclusion: "effective",
    files: { population: list(ids), source: list(ids), sheet: sheet(), evidence: ev(), ...files }, ...p };
}
const codes = (p: Paper) => review(p, S).points.filter((x) => x.level === "blocks").map((x) => x.code);

it("counts working days, not calendar days", () => {
  expect(workdaysBetween("2026-10-02", "2026-10-05")).toBe(1); // Friday to Monday
  expect(workdaysBetween("2026-10-05", "2026-10-05")).toBe(0);
  expect(workdaysBetween("2026-10-05", "2026-10-19")).toBe(10);
  expect(workdaysBetween("2026-10-03", "2026-10-04")).toBe(0); // Saturday to Sunday
});

describe("a clean test", () => {
  it("can be signed as effective", () => {
    const r = review(paper(), S);
    expect(r).toMatchObject({ outcome: "effective", canSign: true, required: 5, tested: 5, exceptions: 0, population: 10 });
  });
});

describe("the list the sample came from", () => {
  it("blocks when the independent record holds items the list does not", () => {
    const r = review(paper({}, { population: list(ids.slice(0, 9)) }), S);
    expect(r.outcome).toBe("unproven");
    expect(r.points.find((p) => p.code === "list-incomplete")!.items).toEqual(["u9 (5 Jan 2026)"]);
  });
  it("blocks when there is no independent record at all", () => {
    expect(codes(paper({}, { source: "employee_id,left_on" }))).toEqual(["no-proof"]);
  });
  it("blocks when the list was pulled before the period ended", () => {
    expect(codes(paper({ extractedOn: "2026-08-31" }))).toEqual(["pulled-early"]);
  });
});

describe("the sample", () => {
  it("does not count a repeated item, or one outside the list or period", () => {
    const k = ["u1", "u1", "u3", "u5", "zz"];
    const r = review(paper({}, { sheet: sheet({}, k), evidence: ev({ zz: "zz,2026-03-02," }, ["u1", "u3", "u5", "zz"]) }), S);
    expect(r.tested).toBe(3);
    expect(codes(paper({}, { sheet: sheet({}, k), evidence: ev({ zz: "zz,2026-03-02," }, ["u1", "u3", "u5", "zz"]) })).sort())
      .toEqual(["repeated", "sample-small", "untraced"]);
  });
  it("does not pass an item with no evidence, whatever the sheet says", () => {
    const r = review(paper({}, { evidence: ev({}, picked.slice(1)) }), S);
    expect(r.items[0].result).toBe("none");
    expect(r.canSign).toBe(false);
    expect(r.points.map((p) => p.code)).toContain("no-evidence");
  });
});

describe("exceptions", () => {
  it("catches one the preparer passed, and a conclusion that does not follow", () => {
    // u3 left Sunday 5 Apr and was disabled Wednesday 15 Apr: 8 working days.
    const r = review(paper({}, { evidence: ev({ u3: "u3,2026-04-15," }) }), S);
    expect(r).toMatchObject({ outcome: "not-effective", canSign: false, exceptions: 1 });
    expect(r.items[1].why).toContain("8 working days");
    expect(r.points.filter((p) => p.level === "blocks").map((p) => p.code)).toEqual(["missed", "conclusion"]);
  });
  it("lets the corrected paper be signed as not effective", () => {
    const p = paper({ conclusion: "ineffective" }, { evidence: ev({ u3: "u3,," }), sheet: sheet({ u3: "u3,fail,still active" }) });
    expect(review(p, S)).toMatchObject({ outcome: "not-effective", canSign: true });
  });
  it("does not ask for more testing of a control that has already failed", () => {
    const k = ["u3", "u5"];
    const r = review(paper({ conclusion: "ineffective" },
      { population: list(ids.slice(0, 9)), sheet: sheet({ u3: "u3,fail," }, k), evidence: ev({ u3: "u3,," }, k) }), S);
    expect(r.canSign).toBe(true);
    expect(r.points.filter((p) => p.level === "skip").map((p) => p.code).sort()).toEqual(["list-incomplete", "sample-small"]);
  });
  it("notices failing evidence that never made it onto the test sheet", () => {
    const e = ev({ u2: "u2,," }, [...picked, "u2"]);
    expect(codes(paper({}, { evidence: e }))).toEqual(["left-out"]);
    expect(codes(paper({}, { evidence: ev({}, [...picked, "u2"]) }))).toEqual([]);
  });
  it("refuses 'not effective' when nothing failed", () => {
    expect(codes(paper({ conclusion: "ineffective" }))).toEqual(["conclusion"]);
  });
});

describe("one exception in a busy control", () => {
  const many = Array.from({ length: 200 }, (_, i) => `u${i}`);
  const big = (n: number, bad: string, conclusion: Paper["conclusion"] = "effective") => {
    const k = many.slice(0, n);
    return paper({ conclusion }, { population: list(many), source: list(many),
      sheet: sheet({ u3: "u3,fail,late" }, k), evidence: ev({ u3: bad }, k) });
  };
  const target = review(big(20, "u3,,"), S).expandTo!;
  it("asks for a set number of extra clean items instead of a verdict", () => {
    const r = review(big(20, "u3,,"), S);
    expect(r).toMatchObject({ outcome: "expand", canSign: false, required: 20 });
    expect(target).toBeGreaterThan(20);
    expect(review(big(target - 1, "u3,,"), S).outcome).toBe("expand");
  });
  it("holds as effective once the extra items are clean", () => {
    expect(review(big(target, "u3,,"), S)).toMatchObject({ outcome: "effective", canSign: true, exceptions: 1 });
  });
  it("also accepts the cautious conclusion without more testing", () => {
    expect(review(big(20, "u3,,", "ineffective"), S)).toMatchObject({ outcome: "not-effective", canSign: true });
  });
  it("never samples away access that was used after the person left", () => {
    const r = review(big(target, "u3,2026-04-20,2026-04-18"), S);
    expect(r.outcome).toBe("not-effective");
  });
});

describe("accepting a point with a reason", () => {
  const p = paper({}, { population: list(ids.slice(0, 9)) });
  const pt = review(p, S).points[0];
  it("lifts a judgement point, only while the facts stay the same", () => {
    const a = [{ code: pt.code, key: pt.key, reason: "Contractor, outside scope per the plan" }];
    expect(review(p, S, a).canSign).toBe(true);
    expect(review(paper({}, { population: list(ids.slice(0, 8)) }), S, a).canSign).toBe(false);
  });
  it("cannot lift a point the evidence contradicts", () => {
    const bad = paper({}, { evidence: ev({ u3: "u3,," }) });
    const a = review(bad, S).points.map((x) => ({ code: x.code, key: x.key, reason: "The client says it is fine" }));
    expect(review(bad, S, a).canSign).toBe(false);
  });
});

describe("the other three programs", () => {
  const one = (program: Paper["program"], evidence: string, head: string, key: string, date = "2026-03-10") => {
    const l = `${head}\n${key},${date}`;
    return review(paper({ program, limitDays: 30 }, { population: l, source: l, sheet: `${head.split(",")[0]},result,note\n${key},pass,`, evidence }), S).items[0];
  };
  const chg = "change_id,developer,tested_on,approved_by,approved_on,deployed_by\n";
  it("changes: approval and test come before release, by someone else", () => {
    const f = (row: string) => one("changes", chg + row, "change_id,deployed_on", "C1");
    expect(f("C1,d1,2026-03-08,m1,2026-03-09,o1").result).toBe("pass");
    expect(f("C1,d1,2026-03-08,m1,2026-03-11,o1").why).toContain("Approved 11 Mar 2026, after release");
    expect(f("C1,d1,2026-03-08,D1,2026-03-09,o1").why).toContain("approved their own");
    expect(f("C1,d1,2026-03-08,m1,2026-03-09,d1").why).toContain("released their own");
    expect(f("C1,d1,,m1,2026-03-09,o1").why).toContain("No test");
    expect(f("C1,d1,2026-03-08,,,o1").why).toContain("No approval");
    expect(f("C1,,2026-03-08,m1,2026-03-09,o1").why).toContain("No developer");
  });
  const acc = "request_id,user_id,role_requested,role_granted,approved_by,approved_on\n";
  it("new access: approved first, by someone else, for the role that was given", () => {
    const f = (row: string) => one("joiners", acc + row, "request_id,granted_on", "R1");
    expect(f("R1,u1,clerk,clerk,m1,2026-03-10").result).toBe("pass");
    expect(f("R1,u1,clerk,admin,m1,2026-03-10").why).toContain("admin");
    expect(f("R1,u1,clerk,clerk,u1,2026-03-10").why).toContain("own access");
  });
  const rev = "review_id,completed_on,accounts_in_system,accounts_reviewed,removals_requested,removals_done,own_account_reviewed\n";
  it("access reviews: on time, every account, every removal, nobody reviewing themselves", () => {
    const f = (row: string) => one("reviews", rev + row, "review_id,due_on", "Q1", "2026-04-30");
    expect(f("Q1,2026-04-30,100,100,4,4,no").result).toBe("pass");
    expect(f("Q1,2026-05-01,100,100,4,4,no").why).toContain("1 day after");
    expect(f("Q1,2026-04-20,100,90,4,3,yes").why).toMatch(/10 of 100 accounts.*1 of 4 removals.*own account/);
    expect(f("Q1,2026-04-20,,,4,4,no").why).toContain("Account counts");
    expect(f("Q1,2026-04-20,100,100,,,no").why).toContain("Removal counts");
    expect(f("Q1,2026-04-20,100,100,4,4,").why).toContain("not recorded");
  });
});

describe("files that cannot be relied on", () => {
  it("gives no verdict and says where the problem is", () => {
    const r = review(paper({}, { evidence: "employee_id,disabled_on,last_login\nu1,5/3/2026," }), S);
    expect(r).toMatchObject({ outcome: "unreadable", canSign: false });
    expect(r.errors[0]).toContain("line 2");
  });
  it("rejects two evidence rows for one item, an unknown result, an empty sheet and a backwards period", () => {
    expect(review(paper({}, { evidence: ev({}, ["u1", ...picked]) }), S).errors[0]).toContain("u1");
    expect(review(paper({}, { sheet: sheet({ u1: "u1,ok," }) }), S).errors[0]).toContain("ok");
    expect(review(paper({}, { sheet: "employee_id,result" }), S).errors[0]).toContain("no items");
    expect(review(paper({ periodStart: "2026-12-01" }), S).outcome).toBe("unreadable");
    expect(review(paper({ extractedOn: "" }), S).outcome).toBe("unreadable");
  });
});

describe("found in review", () => {
  const many = Array.from({ length: 200 }, (_, i) => `u${i}`);
  it("keeps a cautious 'not effective' as not effective, even after enough clean items", () => {
    const k = many.slice(0, 60);
    const r = review(paper({ conclusion: "ineffective" }, { population: list(many), source: list(many),
      sheet: sheet({ u3: "u3,fail,late" }, k), evidence: ev({ u3: "u3,," }, k) }), S);
    expect(r).toMatchObject({ outcome: "not-effective", canSign: true });
  });
  it("does not let a reason settle failing evidence that was left off the sheet", () => {
    const p = paper({}, { evidence: ev({ u2: "u2,," }, [...picked, "u2"]) });
    const a = review(p, S).points.map((x) => ({ code: x.code, key: x.key, reason: "The client says it is fine" }));
    expect(review(p, S, a).canSign).toBe(false);
    const none = paper({}, { evidence: ev({}, picked.slice(1)) });
    const b = review(none, S).points.map((x) => ({ code: x.code, key: x.key, reason: "The client says it is fine" }));
    expect(review(none, S, b).canSign).toBe(false);
  });
  it("does not say nothing failed when a tolerated exception is on file", () => {
    const k = many.slice(0, 60);
    const r = review(paper({}, { population: list(many.slice(0, 199)), source: list(many),
      sheet: sheet({ u3: "u3,fail,late" }, k), evidence: ev({ u3: "u3,," }, k) }), S);
    expect(r.outcome).toBe("unproven");
    expect(r.reason).not.toContain("Nothing tested has failed");
    expect(r.reason).toContain("1 exception in 60");
  });
  it("does not say the paper calls a control working when it was concluded not effective", () => {
    const r = review(paper({ conclusion: "ineffective" }, { evidence: ev({ u3: "u3,," }) }), S);
    expect(r).toMatchObject({ outcome: "not-effective", canSign: false });
    expect(r.headline).not.toContain("says it works");
  });
  it("does not say an item agrees with the evidence when the team marked it fail", () => {
    expect(review(paper({}, { sheet: sheet({ u3: "u3,fail," }) }), S).items[1].why).not.toContain("Agrees");
  });
  it("asks about one id with two dates instead of silently using the first", () => {
    expect(codes(paper({}, { source: `${list(ids)}\nu3,2026-06-20` }))).toEqual(["two-dates"]);
    expect(codes(paper({}, { population: `${list(ids)}\nu3,2026-06-20` }))).toEqual(["two-dates"]);
    expect(codes(paper({}, { source: `${list(ids)}\nu3,${day(3)}` }))).toEqual([]);
  });
});
