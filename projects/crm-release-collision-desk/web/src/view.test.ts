import { expect, it } from "vitest";
import type { Issue, Report, Workspace } from "./types";
import { headline, placeFor, releaseNote } from "./view";

const report = (x: Partial<Report>): Report => ({
  included: ["A"], issues: [], not_checked: [], fixes: [], hours: { Ines: { used: 2, has: 5 } }, over: [], verdict: "go", confirm: [], traces: {},
  today: { emails: 0, tasks: 0 }, after: { emails: 0, tasks: 0 }, saves: 1, records: 1, money: "premium", ...x,
});
const issue = (loud: boolean) => ({ title: "X stops", detail: "Why.", loud }) as Issue;
const w: Workspace = {
  org: { "salesforce/objects/Case__c/fields/A__c.field-meta.xml": "" }, records: "", events: "", admins: { Ines: 5 },
  changes: ["A", "B"].map((id) => ({ id, title: `Title ${id}`, owner: "Ines", asked_by: "", hours: 1, saves: 1, deletes: [], replaces: [], files: {} })),
};

it("says stop, unsure, over hours and go in different words", () => {
  expect(headline(report({ issues: [issue(false), issue(true)] }), 2)).toBe("1 change of 2: do not release. 2 things break, 1 without an error message.");
  expect(headline(report({ verdict: "unsure", not_checked: [{ file: "a", why: "b" }] }), 1)).toContain("not cleared");
  expect(headline(report({ over: ["Ines"] }), 2)).toContain("Ines has too few hours");
  expect(headline(report({}), 1)).toContain("may go");
});

it("gives the reason for what is left out only when it belongs to this set", () => {
  const best = { included: ["A"], fixes: [], saves: 1, complete: true, left_out: [{ id: "B", why: "No hours." }] };
  expect(releaseNote(w, report({}), best)).toContain("- B Title B (Ines). No hours.");
  expect(releaseNote(w, report({ included: ["A"] }), { ...best, included: ["B"] })).not.toContain("No hours.");
});

it("puts a file from disk where the org has it", () => {
  expect(placeFor("A__c.field-meta.xml", w)).toBe("salesforce/objects/Case__c/fields/A__c.field-meta.xml");
  expect(placeFor("New.validationRule-meta.xml", w)).toBe("salesforce/objects/Case__c/validationRules/New.validationRule-meta.xml");
});

it("survives a report that still names a change which is gone", () => {
  expect(releaseNote(w, report({ included: ["A", "Z"] }), null)).toContain("- A Title A");
});
