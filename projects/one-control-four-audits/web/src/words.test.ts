import { describe, expect, it } from "vitest";
import type { Answer, Book, Cell, Control, Option } from "./types";
import { and, applyOption, calendarCsv, newest, note, oneAnswer, square, strictest } from "./words";

const logs: Control = { id: "logs", name: "Logs kept", measure: "Days", unit: "days", more_is_better: true, systems: ["gov"], fix_days: 9, grows_daily: false, hours: 1, risk: "low", points: 5, plan_exempt: false,
  tests: { soc2: { ref: "CC7.2", limit: 90, window: 3 }, fedramp: { ref: "AU-11", limit: 365, window: 90 } } };
const book: Book = {
  as_of: "2027-01-04", points_lost_elsewhere: 0, controls: [logs],
  regimes: [{ id: "soc2", name: "SOC 2", date: "2027-06-30", start: "2026-07-01" }, { id: "fedramp", name: "FedRAMP", date: "2027-03-15", start: null }],
  systems: [{ id: "gov", name: "=Government", owner: "Cloud, Ops", scope: ["soc2", "fedramp"], core: [] }],
  evidence: [{ control: "logs", system: "gov", date: "2026-12-18", value: 271 }, { control: "logs", system: "gov", date: "2026-09-01", value: 400 }],
};

describe("one answer for every auditor", () => {
  it("takes the strictest limit in either direction", () => {
    expect(strictest(book, logs, "gov")).toMatchObject({ limit: 365, by: ["fedramp"] });
    expect(strictest(book, { ...logs, more_is_better: false }, "gov")).toMatchObject({ limit: 90, by: ["soc2"] });
  });
  it("uses the newest reading, whatever its place in the list", () => expect(newest(book, "logs", "gov")!.value).toBe(271));
  it("says which audits the figure meets and which it does not", () =>
    expect(oneAnswer(book, logs, "gov")).toBe("=Government: 271 days on 18 Dec 2026. Meets SOC 2, not FedRAMP. Hold it to at least 365 days."));
});

describe("the grid", () => {
  const span = (state: "fix" | "collect" | "ok", last: string) => ({ first: "2027-01-01", last, state, ready: null, reading: null });
  const cell = (state: Cell["state"], windows: Cell["systems"][number]["windows"]): Cell => ({ control: "logs", regime: "soc2", state, systems: [{ system: "gov", state, windows }] });
  it("names the first date that matters", () =>
    expect(square(cell("fix", [span("fix", "2027-06-30"), span("fix", "2027-03-31"), span("collect", "2027-01-31")])).text).toBe("fix by 31 Mar"));
});

describe("choices and files", () => {
  const option = (o: Partial<Option>): Option => ({ kind: "date", go: "fix", short: [], score: null, pulls: 0, ...o });
  it("changes only the audit in question", () => {
    expect(applyOption(book, "fedramp", option({ day: "2027-03-22" })).regimes.map((r) => r.date)).toEqual(["2027-06-30", "2027-03-22"]);
    expect(applyOption(book, "fedramp", option({ kind: "scope", system: "gov" })).systems[0].scope).toEqual(["soc2"]);
  });
  it("saves cells a spreadsheet cannot run", () => {
    const csv = calendarCsv(book, [{ control: "logs", system: "gov", owner: "Cloud, Ops", from: "2027-01-04", to: "2027-03-15", day: "2027-03-08", serves: ["fedramp", "soc2"], windows: 2, hours: 1 }]);
    expect(csv.split("\n")[1]).toBe(`2027-03-08,2027-01-04,2027-03-15,"Cloud, Ops",Logs kept,Days,'=Government,FedRAMP + SOC 2,1`);
  });
  it("joins words", () => expect([and([]), and(["a"]), and(["a", "b", "c"])]).toEqual(["", "a", "a, b and c"]));
});

describe("the note", () => {
  const cell = (control: string): Cell => ({ control, regime: "fedramp", state: "open", consequence: "Stays open", systems: [{ system: "gov", state: "open", windows: [] }] });
  const both = { ...book, controls: [logs, { ...logs, id: "crypto", name: "Encryption", risk: "high" as const }] };
  const answer: Answer = { as_of: book.as_of, verdicts: [], cells: [cell("logs"), cell("crypto")], split: [], calendar: { list: [], shared: 1, separate: 2, hours: 1, separate_hours: 2 } };
  it("sends a high risk to the Audit Committee and leaves a low one with the head of security", () => {
    const text = note(both, answer);
    expect(text.indexOf("Audit Committee to accept")).toBeLessThan(text.indexOf("- Encryption on"));
    expect(text.indexOf("- Encryption on")).toBeLessThan(text.indexOf("head of security to accept"));
    expect(text.indexOf("head of security to accept")).toBeLessThan(text.indexOf("- Logs kept on"));
  });
});
