import { describe, expect, it } from "vitest";
import { parseContract, parseCsv, parseHistory, parseReport } from "./parse";
import { CONTRACT, HEAD } from "./testkit";

describe("ticket history", () => {
  it("reads quoted commas, quotes and line breaks and keeps line numbers", () => {
    const { rows } = parseCsv('a,b\n"x, ""y""\nz",2\n\n3,4\n');
    expect(rows).toEqual([
      { line: 2, cells: ['x, "y"\nz', "2"] },
      { line: 5, cells: ["3", "4"] },
    ]);
  });
  it("accepts audit column names, stored codes and times with an offset", () => {
    const parsed = parseHistory(
      "documentkey;sys_created_on;user;user_side;fieldname;newvalue\n" +
        "INC1;2026-11-02 09:00:00;x;caller;priority;2 - High\n" +
        "INC1;2026-11-02 09:00:00;x;caller;state;1\n" +
        "INC1;2026-11-02 09:00:00;x;us;assignment_group;NOC\n" +
        "INC1;2026-11-02T03:00:00-08:00;x;provider;hold_reason;1\n" +
        "INC1;2026-11-02T11:00:00Z;x;provider;state;3\n",
    );
    expect(parsed.problems).toEqual([]);
    const events = parsed.value.get("INC1")!.events;
    expect(events.map((e) => e.value)).toEqual(["P2", "New", "NOC", "Awaiting Caller", "On Hold"]);
    expect(events[3].at).toBe(events[4].at);
  });
  it("names the line and leaves the ticket out of the judgement when a row cannot be read", () => {
    const parsed = parseHistory(HEAD + "INC1,2026-13-45 09:00:00,x,caller,state,New\nINC2,2026-11-02 09:00:00,x,boss,state,New");
    expect(parsed.problems.map((p) => p.line)).toEqual([2, 3]);
    expect(parsed.value.get("INC1")!.unusable).toMatch(/line 2/);
  });
  it("refuses a day that does not exist", () => {
    expect(parseHistory(HEAD + "INC1,2026-02-30 09:00:00,x,caller,state,New").problems).toHaveLength(1);
  });
  it("says which column is missing", () => {
    expect(parseHistory("number,at\nINC1,2026-11-02 09:00:00").problems[0].message).toMatch(/side, field, new_value/);
  });
});

describe("provider report", () => {
  it("rejects a second row for the same ticket and a clock that is not a number", () => {
    const parsed = parseReport("provider,number,priority,clock_minutes,met\nA,INC1,P2,10,yes\nA,INC1,P2,10,yes\nA,INC2,P2,-,yes");
    expect(parsed.value).toHaveLength(1);
    expect(parsed.problems.map((p) => p.line)).toEqual([3, 4]);
  });
});

describe("contract", () => {
  const broken = (from: string, to: string) => parseContract(CONTRACT.replace(from, to));
  it("points at what is wrong instead of guessing", () => {
    expect(broken("month: 2026-11", "month: November").problems[0].message).toMatch(/month/);
    expect(broken("monthly_fee: 10000", "monthly_fee: lots").problems[0].message).toMatch(/monthly_fee/);
    expect(broken("America/Los_Angeles", "America/Nowhere").problems[0].message).toMatch(/timezone/);
    expect(broken('to: "18:00"', 'to: "07:00"').problems[0].message).toMatch(/service_hours/);
    expect(broken("clock: 24x7", "clock: always").problems[0].message).toMatch(/clock/);
    expect(broken("providers:", "providers: [").value).toBeNull();
    expect(parseContract("").value).toBeNull();
  });
  it("sorts credit tiers so that the order in the file does not matter", () => {
    const c = broken("[{ below: 95, percent: 4 }, { below: 80, percent: 12 }]", "[{ below: 80, percent: 12 }, { below: 95, percent: 4 }]");
    expect(c.value!.providers[0].levels.P2!.credits.map((t) => t.below)).toEqual([80, 95]);
  });
});
