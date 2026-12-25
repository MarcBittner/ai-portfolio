import { describe, expect, it } from "vitest";
import { accept, audit, brief, briefText, current, newDesk, orderFix, escalate, paper, recordCause, restore, save, status, takeExport, type Desk } from "./desk";
import { parseTime } from "./records";
import { SNAPSHOTS } from "./sample";

const T = (s: string) => parseTime(s)!;
const TOKEN = "C1|Data warehouse/nightly-export-token", LOCAL = "C1|Reporting tool/lena-local", WIKI = "C1|Team wiki/omar.haddad";
const start = () => newDesk(SNAPSHOTS[0].texts, T(SNAPSHOTS[0].asOf));
const load = (d: Desk, i: number) => ok(takeExport(d, SNAPSHOTS[i].texts, T(SNAPSHOTS[i].asOf)));
function ok(r: Desk | string): Desk { if (typeof r === "string") throw new Error(r); return r; }
const st = (d: Desk, key: string) => status(d, key).label;
const reason = "Wiki holds no client data";

describe("Monday", () => {
  it("shows six controls effective on paper and none proven", () => {
    const d = start();
    expect(paper(d)).toEqual({ effective: 6, proven: 0 });
    expect(d.controls.map((c) => c.verdict)).toEqual(["fails", "fails", "fails", "cannot_tell", "fails", "fails"]);
    expect(current(d).map((f) => [f.key, f.score])).toEqual([
      [TOKEN, 25], ["C3|deck-builder", 16], ["C6|invoice-agent", 16], [LOCAL, 12], ["C3|lead-scorer|owner", 12],
      ["C2|Billing/ruth.admin|2026-Q3", 10], ["C2|Code host/kenji.admin|removal", 9], ["C5|report-writer", 8],
      [WIKI, 6], ["C2|Single sign-on/ines.admin|2026-Q3", 6],
    ]);
  });
});

describe("decisions", () => {
  it("refuses to accept what is an incident, above the limit, past, too long or without a reason", () => {
    const d = start();
    expect(accept(d, TOKEN, T("2026-12-31"), reason)).toMatch(/Counsel/);
    expect(accept(d, LOCAL, T("2026-12-31"), reason)).toMatch(/12 is above your limit of 9/);
    expect(accept(d, "C2|Billing/ruth.admin|2026-Q3", T("2026-12-31"), reason)).toMatch(/already happened/);
    expect(accept(d, WIKI, T("2027-03-08"), reason)).toMatch(/90 days/);
    expect(accept(d, WIKI, T("2026-12-06"), reason)).toMatch(/after the export/);
    expect(accept(d, WIKI, T("2026-12-31"), "  ok  ")).toMatch(/reason/);
    expect(st(ok(accept(d, WIKI, T("2027-03-07"), reason)), WIKI)).toBe("Accepted until 7 Mar 2027");
  });
  it("lets a higher limit change the answer, and a lower one end an acceptance", () => {
    const d = { ...start(), limit: 12 };
    const a = ok(accept(d, LOCAL, T("2026-12-31"), reason));
    expect(st(a, LOCAL)).toMatch(/^Accepted/);
    expect(st({ ...a, limit: 9 }, LOCAL)).toBe("Acceptance no longer holds");
  });
  it("gives 1, 7 or 30 days by score", () => {
    const d = start();
    const due = (k: string) => ok(orderFix(d, k)).decisions[k].due! - d.asOf;
    expect([TOKEN, LOCAL, WIKI].map((k) => due(k) / 86400000)).toEqual([1, 7, 30]);
  });
  it("wants a cause for what already happened, not a fix", () => {
    const d = start(), k = "C2|Billing/ruth.admin|2026-Q3";
    expect(orderFix(d, k)).toMatch(/already happened/);
    expect(recordCause(d, k, "short")).toMatch(/cause/);
    expect(st(ok(recordCause(d, k, "Billing was missing from the review list")), k)).toBe("On record, cause known");
    expect(recordCause(d, WIKI, "Billing was missing from the review list")).toMatch(/still open/);
  });
});

describe("the next export decides, not the ticket", () => {
  it("shows a closed ticket with open access as failing and overdue", () => {
    const d = load(ok(escalate(start(), TOKEN)), 1);
    expect(status(d, TOKEN)).toMatchObject({ label: "Overdue, still failing" });
    expect(status(d, TOKEN).detail).toContain("FIX-41");
  });
  it("does not take a vanished account as proof, and accepts it when the row is back", () => {
    let d = load(ok(orderFix(start(), LOCAL)), 1);
    expect(st(d, LOCAL)).toBe("Not proven");
    expect(d.controls[0].verdict).toBe("fails");
    d = load(d, 2);
    expect(st(d, LOCAL)).toBe("Closed, cause missing");
  });
  it("marks real fixes as proven and moves the count", () => {
    const d = load(start(), 1);
    for (const k of ["C3|deck-builder", "C3|lead-scorer|owner", "C5|report-writer", "C6|invoice-agent", "C2|Code host/kenji.admin|removal"]) expect(st(d, k)).toBe("Fixed and proven");
    expect(paper(d)).toEqual({ effective: 6, proven: 4 });
  });
  it("keeps the late token on record after it is closed, for counsel and with a cause", () => {
    let d = load(load(start(), 1), 2);
    expect(d.controls[0].verdict).toBe("past");
    expect(st(d, TOKEN)).toBe("Closed, counsel must see it");
    d = ok(escalate(d, TOKEN));
    expect(st(d, TOKEN)).toBe("Closed, cause missing");
    d = ok(recordCause(d, TOKEN, "Tokens were not on the offboarding list"));
    expect(st(d, TOKEN)).toBe("With counsel, cause known");
  });
  it("ends an acceptance when the risk grew or its date passed", () => {
    const a = ok(accept(start(), WIKI, T("2026-12-10"), reason));
    const used = SNAPSHOTS[0].texts.accounts.replace("2026-11-19T10:02Z", "2026-12-08T10:02Z");
    const grown = ok(takeExport(a, { ...SNAPSHOTS[0].texts, accounts: used }, T("2026-12-09T08:00Z")));
    expect(status(grown, WIKI).detail).toContain("grew from 6 to 10");
    const later = ok(takeExport(a, SNAPSHOTS[0].texts, T("2026-12-11T08:00Z")));
    expect(status(later, WIKI).detail).toContain("ended on 10 Dec 2026");
  });
  it("says so when a proven fix comes back", () => {
    const d = ok(takeExport(load(start(), 1), SNAPSHOTS[0].texts, T("2026-12-12T08:00Z")));
    expect(st(d, "C5|report-writer")).toBe("Came back");
  });
  it("refuses an older export and records with faults, and keeps the desk as it was", () => {
    const d = load(start(), 1);
    expect(takeExport(d, SNAPSHOTS[0].texts, T("2026-12-07T08:00Z"))).toMatch(/not newer/);
    expect(takeExport(d, { ...SNAPSHOTS[1].texts, people: "" }, T("2026-12-12"))).toMatch(/fault/);
  });
});

describe("what cannot be made to disappear", () => {
  const edit = (i: number, file: "accounts" | "people", from: string | RegExp, to: string) => {
    const t = SNAPSHOTS[i].texts, text = t[file].replace(from, to);
    expect(text).not.toBe(t[file]);
    return { ...t, [file]: text };
  };
  const same = (d: Desk) => expect(restore(JSON.parse(JSON.stringify(save(d))))).toEqual(d);
  it("keeps a missed review on record in the next quarter, with a cause to give", () => {
    const k = "C2|Billing/ruth.admin|2026-Q3";
    let d = ok(takeExport(load(start(), 2), SNAPSHOTS[2].texts, T("2027-01-05T08:00Z")));
    expect(st(d, k)).toBe("Missed, cause missing");
    expect(d.controls[1].verdict).toBe("past");
    expect(briefText(d)).toContain("Billing/ruth.admin had no valid review in 2026-Q3. Cause not known yet.");
    same(d);
    d = ok(recordCause(d, k, "Billing was missing from the review list"));
    expect(st(d, k)).toBe("On record, cause known");
  });
  it("keeps the use after leaving when the token gets a new owner", () => {
    const d = ok(takeExport(ok(escalate(start(), TOKEN)), edit(1, "accounts", "s.ortega-contract@", "tom.adeyemi@"), T("2026-12-11T16:00Z")));
    expect(st(d, TOKEN)).toBe("Closed, cause missing");
    expect(brief(d)[0].lines[0]).toContain("Counsel: decide whether");
    same(d);
  });
  it("keeps it when HR drops the leaver, or when the date of last use is blanked", () => {
    for (const t of [edit(1, "people", /P04.*\n/, ""), edit(1, "accounts", "2026-12-10T02:10Z", "")]) {
      const d = ok(takeExport(ok(escalate(start(), TOKEN)), t, T("2026-12-11T16:00Z")));
      expect(current(d).find((f) => f.key === TOKEN)).toMatchObject({ incident: true, past: false, score: 25 });
      expect(brief(d)[0].lines[0]).toContain("Counsel: decide whether");
      same(d);
    }
  });
  it("still asks counsel when the account has vanished from the export", () => {
    const d = ok(takeExport(ok(escalate(start(), TOKEN)), edit(1, "accounts", /Data warehouse,nightly.*\n/, ""), T("2026-12-11T16:00Z")));
    expect(st(d, TOKEN)).toBe("Not proven");
    expect(brief(d)[0].lines[0]).toContain("Counsel: decide whether");
  });
  it("does not take a disable date from before the last export, which showed the account open", () => {
    const d = ok(takeExport(start(), edit(1, "accounts", "2026-12-08T09:05Z", "2026-11-20T17:30Z"), T("2026-12-11T16:00Z")));
    expect(status(d, WIKI)).toMatchObject({ label: "Not proven", open: true });
    expect(status(d, WIKI).detail).toContain("earlier export showed it active");
  });
  it("says in the brief that counsel has not been told yet", () => {
    expect(briefText(load(load(start(), 1), 2))).toContain("Counsel has not been told yet.");
  });
  it("lets an acceptance run through its last day", () => {
    const d = ok(takeExport(ok(accept(start(), WIKI, T("2026-12-10"), reason)), SNAPSHOTS[0].texts, T("2026-12-10T08:00Z")));
    expect(st(d, WIKI)).toBe("Accepted until 10 Dec 2026");
  });
});

describe("doubt and reload", () => {
  const onlyLocal = () => {
    const t = SNAPSHOTS[1].texts;
    const accounts = t.accounts.split("\n").map((l) => (l.includes("nightly-export-token") ? l.replace("active", "disabled").replace(/,$/, ",2026-12-11T03:00Z") : l)).join("\n");
    return ok(takeExport(start(), { ...t, accounts }, T("2026-12-11T16:00Z")));
  };
  it("does not call a control working while one of its fixes is unproven, also after a reload", () => {
    const d = onlyLocal();
    expect(d.controls[0].verdict).toBe("cannot_tell");
    expect(restore(JSON.parse(JSON.stringify(save(d))))).toEqual(d);
  });
});

describe("what the audit date changes", () => {
  it("counts the days of proof after the last fix", () => {
    let d = start();
    expect(audit(d, "C5")).toContain("No decision yet");
    d = ok(orderFix(d, "C5|report-writer"));
    expect(audit({ ...d, audit: T("2027-01-25") }, "C5")).toContain("41 days of proof");
    expect(audit({ ...d, audit: T("2027-01-05") }, "C5")).toContain("Only 21 days of proof");
    expect(audit({ ...d, audit: T("2026-12-10") }, "C5")).toContain("after the audit");
    expect(audit(d, "C4")).toContain("Nothing to show yet");
    expect(audit(load(d, 1), "C4")).toContain("Ready to show");
  });
});

describe("leadership brief", () => {
  it("puts the decision first, names what is undecided and has no rule codes", () => {
    const d = load(ok(accept(ok(escalate(start(), TOKEN)), WIKI, T("2027-01-31"), reason)), 1);
    const text = briefText(d);
    expect(text).toContain("The register calls 6 of 6 controls effective. The records prove 4.");
    expect(brief(d)[0].heading).toBe("Decisions we need from you");
    expect(brief(d)[0].lines[0]).toContain("Counsel: decide whether");
    expect(text).toContain("FIX-41");
    expect(text).not.toMatch(/C\d\||undefined|NaN/);
  });
  it("does not hide an open risk that nobody has decided on", () => {
    expect(briefText(start())).toContain("Not decided yet");
  });
});
