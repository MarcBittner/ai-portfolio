import { describe, expect, it } from "vitest";
import { evidenceCsv, letter } from "./letter";
import { load } from "./load";
import { reviewAll, type Choices } from "./review";
import { SAMPLE_CONTRACT, SAMPLE_HISTORY, SAMPLE_REPORT, SAMPLE_TODAY } from "./sample";
import type { RuleId } from "./types";
import { advise, evidence, survives } from "./words";

const loaded = load({ contract: SAMPLE_CONTRACT, history: SAMPLE_HISTORY, report: SAMPLE_REPORT });
const c = loaded.contract!;
function all(over: Partial<Choices> = {}) {
  return reviewAll(c, loaded.history, loaded.report, () => ({ today: SAMPLE_TODAY, dropped: new Set<RuleId>(), conceded: new Set<string>(), ...over }));
}
const of = (name: string, over: Partial<Choices> = {}) => all(over).find((r) => r.terms.name.startsWith(name))!;
const find = (name: string, title: string) => of(name).tickets.find((t) => t.title.startsWith(title))!;

describe("the sample month", () => {
  it("loads without a problem and puts the open claim first", () => {
    expect(loaded.problems).toEqual([]);
    expect(all().map((r) => [r.terms.name, r.decision])).toEqual([
      ["Norvane Networks", "dispute"],
      ["Pellworth Endpoint", "correct"],
      ["Quillmere Rooms", "too-late"],
    ]);
  });

  it("only the planted tickets differ from the report", () => {
    expect(of("Norvane").tickets).toHaveLength(8);
    expect(of("Pellworth").tickets).toHaveLength(1);
    expect(of("Quillmere").tickets).toHaveLength(3);
    for (const r of all()) expect(r.unjudged).toEqual([]);
  });

  it("Norvane: 27 of 28 becomes 24 of 31, and one lost ticket costs a tier", () => {
    const r = of("Norvane");
    const [p1, p2, p3] = r.levels;
    expect(p1.contract).toMatchObject({ met: 5, total: 6, credit: 0, lowVolume: true });
    expect(p2.reported).toMatchObject({ met: 27, total: 28, credit: 0 });
    expect(p2.contract).toMatchObject({ met: 24, total: 31, credit: 5760 });
    expect(p3.reported).toMatchObject({ met: 38, total: 40 });
    expect(p3.contract).toMatchObject({ met: 36, total: 39, credit: 0 });
    expect(r).toMatchObject({ gain: 5760, deadline: "2026-12-17", daysLeft: 3, plan: ["P2"] });
    expect(r.ladder).toEqual([5760, 3840, 3840, 3840, 1920, 1920, 0]);
    expect(survives(r)).toEqual({ lost: 6, open: false });
    // The README sends the reader to this ticket.
    expect(find("Norvane", "Remote staff")).toMatchObject({ number: "INC0041374", reported: { minutes: 210 }, contract: { minutes: 740 } });
  });

  it("Norvane: no single point of the contract takes the claim to zero", () => {
    for (const p of of("Norvane").points) expect(p.creditWithout).toBeGreaterThanOrEqual(3840);
  });

  it("Pellworth: 88.6 % was their count, 40 of 44 is right, so no credit is due", () => {
    const r = of("Pellworth");
    expect(r.levels[1].contract).toMatchObject({ met: 40, total: 44, credit: 0 });
    expect(r).toMatchObject({ offered: 2480, due: 0 });
    // 30 h 50 min reported, 18 h 50 min by the contract. They restarted no clock, so the page must not say they did.
    expect(evidence(r.tickets[0], r, c)).toEqual([
      {
        rule: "arithmetic",
        text: "The report says P3, 30 h 50 min. By the contract the history gives P3, 18 h 50 min. The difference is the time the ticket spent with Endpoint Engineering: 12 h.",
      },
    ]);
  });

  it("Quillmere: the advice turns when the review is held in time", () => {
    expect(of("Quillmere")).toMatchObject({ gain: 740, deadline: "2026-12-10", decision: "too-late" });
    expect(of("Quillmere", { today: "2026-12-10" })).toMatchObject({ gain: 740, decision: "dispute" });
  });

  it("keeps the ticket that bounced between two providers out of the claim and shows it", () => {
    expect(of("Norvane").gaps).toEqual([
      expect.objectContaining({ waited: 2220, target: 1200, byHolder: { "Service Desk": 30, "Norvane NOC": 1080, "Pellworth Devices": 1110 } }),
    ]);
  });
});

describe("what goes to the provider", () => {
  it("quotes the times that carry each point", () => {
    const r = of("Norvane");
    const text = (title: string) => evidence(find("Norvane", title), r, c).map((e) => e.text).join(" ");
    expect(text("Remote staff")).toBe("The caller answered on Tue 10 Nov 11:40. The ticket stayed on hold until Tue 10 Nov 20:30.");
    expect(text("Finance floor")).toBe("Opened as P2. Norvane Networks lowered it to P3 on Thu 19 Nov 16:30, 1 h 30 min after the P2 target had passed.");
    expect(text("Printer network")).toContain("Resolved on Tue 3 Nov 17:00, reopened on Thu 5 Nov 09:00");
    expect(text("Core switch")).toContain("Passed to Pellworth Devices on Tue 24 Nov 11:00 and back on Tue 24 Nov 11:40");
  });

  it("asks for the credit, the plan and nothing that was given up", () => {
    const full = letter(of("Norvane"), c);
    expect(full).toContain("Notice of dispute");
    expect(full).toContain("Credit $5,760 for November 2026.");
    expect(full).toContain("improvement plan for P2");
    expect(full).toContain("Schedule C 4.2");
    expect(full).toContain("5 of 6 (83.3 %). Required: 95 %. This stays inside the low volume clause.");
    const vpn = find("Norvane", "Remote staff").number;
    const less = letter(of("Norvane", { conceded: new Set([vpn]) }), c);
    expect(full).toContain(vpn);
    expect(less).not.toContain(vpn);
    expect(less).toContain("Credit $3,840 for November 2026.");
  });

  it("leaves out tickets that rested on a point given up", () => {
    const vpn = find("Norvane", "Remote staff").number;
    const text = letter(of("Norvane", { dropped: new Set<RuleId>(["hold-after-reply"]) }), c);
    expect(text).not.toContain(vpn);
    expect(text).toContain("Credit $3,840");
  });

  it("speaks to the provider, not about it", () => {
    for (const r of all()) expect(letter(r, c)).not.toMatch(/\b(their|they)\b/i);
    const full = letter(of("Norvane"), c);
    expect(full).toContain("Left out of your report (Schedule C 7.1). You resolved it on");
    expect(full).toContain("You lowered it to P3");
  });

  it("does not claim money after the window has closed", () => {
    const text = letter(of("Quillmere"), c);
    expect(text).toContain("not a claim for a credit");
    expect(text).not.toContain("$740");
    expect(letter(of("Pellworth"), c)).toContain("do not issue the credit");
  });

  it("keeps formulas out of the spreadsheet", () => {
    const r = of("Quillmere");
    r.tickets[0].title = "=HYPERLINK(1)";
    expect(evidenceCsv(r, c)).toContain("'=HYPERLINK(1)");
  });

  it("explains itself in one paragraph", () => {
    const a = advise(of("Norvane"), c);
    expect(a.title).toBe("Dispute the November report of Norvane Networks by Thu 17 Dec");
    expect(a.why).toBe(
      "They report P2 at 96.4 %. Your ticket history says 77.4 %, and the contract asks for 95 %. That is a credit of $5,760. Their own figures give none. P2 has now failed in 3 of the last six months, which lets you require an improvement plan. 3 business days left.",
    );
  });
});

describe("files that do not fit together", () => {
  it("names a provider the contract does not know and stops when a file is empty", () => {
    const report = SAMPLE_REPORT.replace(/Quillmere Rooms/g, "Quilmere Rooms");
    const l = load({ contract: SAMPLE_CONTRACT, history: SAMPLE_HISTORY, report });
    expect(l.problems.map((p) => p.message).join(" ")).toContain('"Quilmere Rooms" is not a provider');
    expect(load({ contract: SAMPLE_CONTRACT, history: "", report }).contract).toBeNull();
  });
});
