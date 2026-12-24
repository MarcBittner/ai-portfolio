import { describe, expect, it } from "vitest";
import { EXAMPLE, goodRules, pickText, readOwn, saw, why, START, type SignupRow } from "./lib";

const head = "time,form,network,address,seconds,hidden,result\n";

describe("the reader's own table", () => {
  it("reads rows and puts numbers in the place of networks and addresses", () => {
    const own = readOwn(head + '2026-03-02 09:00,"Choir, news",10.0.0.1,Anna@example.org,14,no,confirmed\n2026-03-02T09:01:30Z,Garden,10.0.0.1,anna@example.org,2.5,yes,\n');
    // 2026-03-02 09:00 UTC is 20,514 days and 9 hours after 1970: 20514 * 86400 + 32400.
    expect(own).toEqual({ forms: ["Choir, news", "Garden"], rows: [
      [1772442000, 0, "network 1", "address 1", 14, false, "confirmed"], [1772442090, 1, "network 1", "address 1", 2.5, true, "none"]] });
    expect(JSON.stringify(own)).not.toMatch(/10\.0\.0\.1|anna/i);
  });
  it("takes semicolons, tabs and columns in another order", () => {
    expect(readOwn("result;hidden;seconds;address;network;form;time\nbounced;0;3;a;n;F;2026-03-02 09:00").rows[0][6]).toBe("bounced");
    expect(readOwn(head.replaceAll(",", "\t") + "2026-03-02 09:00\tF\tn\ta\t3\tno\tnone").rows).toHaveLength(1);
  });
  it.each([
    ["", "The table is empty."], ["time,form\nx,y", "Missing: network, address"], [head, "no signup"],
    [head + "yesterday,F,n,a,3,no,none", "Line 2: the time “yesterday”"], [head + "2026-02-30 09:00,F,n,a,3,no,none", "does not exist"],
    [head + "2026-03-02 09:00,F,n,a,quick,no,none", "“quick” are not a number"], [head + "2026-03-02 09:00,F,n,a,-1,no,none", "not a number"],
    [head + "2026-03-02 09:00,F,n,a,3,maybe,none", "hidden must be yes or no"], [head + "2026-03-02 09:00,F,n,a,3,no,opened", "the result “opened”"], [head + "2026-03-02 09:00,F,,a,3,no,none", "cannot be empty"],
  ])("names what is wrong: %#", (text, says) => { expect(() => readOwn(text)).toThrow(says); });
  it("shortens a long wrong value in the message", () => {
    let said = "";
    try { readOwn(head + `2026-03-02 09:00,F,n,a,${"q".repeat(400)},no,none`); } catch (e) { said = (e as Error).message; }
    expect(said).toBe(`Line 2: the seconds “${"q".repeat(30)}…” are not a number.`);
  });
  it("refuses more rows than the server takes", () => {
    expect(() => readOwn(head + "2026-03-02 09:00,F,n,a,3,no,none\n".repeat(5001))).toThrow("At most 5,000 signups");
  });
  it("reads its own example", () => expect(readOwn(EXAMPLE).rows).toHaveLength(13));
});

describe("limits kept from the last visit", () => {
  it("are used only when every number is there", () => {
    expect(goodRules(START)).toBe(true);
    expect(goodRules({ ...START, days: "4" })).toBe(false);
    expect(goodRules({ ...START, guardDays: { hidden: 1 } })).toBe(false);
    expect(goodRules(null)).toBe(false);
  });
});

describe("the words", () => {
  it("say what a set of guards does", () => {
    expect(pickText({ hidden: 1, fast: null, network: 5, surge: null, address: null })).toBe("at most 5 signups from one network in 10 minutes, and a hidden field");
    expect(pickText({ hidden: null, fast: null, network: null, surge: null, address: null })).toBe("no guard");
  });
  it("give a reason from the numbers", () => {
    expect(why({ in: true, bad: 44, lost: 0, complaintShare: 0.0157, bounceShare: 0.0137, days: 0 })).toBe("Without it, 44 more bad emails go out: 1.57% complaints, 1.37% bounces. It turns away nobody real.");
    expect(why({ in: false, bad: 0, lost: 1, complaintShare: 0, bounceShare: 0, days: 0.5 })).toBe("On top of the advice it would turn away 1 more real person. It needs 0.5 days more than you have.");
  });
  it("tell what the guard saw", () => {
    expect(saw({ guard: "network", inWindow: 4 } as SignupRow)).toBe("number 4 from this network in 10 minutes");
  });
});
