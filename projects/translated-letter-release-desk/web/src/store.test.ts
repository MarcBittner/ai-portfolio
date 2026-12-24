import { describe, expect, it } from "vitest";
import { changeVersion, decisionsOf, finishReread, load, logReads, recordFix, recordText, reportError, save, setTemplate, start, type State } from "./store";
import { planLanguage } from "./plan";
import { STREAMS } from "./sample";

const id = STREAMS[0].id;
const verdict = (s: State, stream = id) => decisionsOf(s).find((d) => d.stream.id === stream)!;

describe("an error that reached a resident, and the way back", () => {
  it("stops the stream, counts the letters to re-read, and needs a fix and new reads before a spot check returns", () => {
    let s = start();
    expect(verdict(s).verdict).toBe("spot");
    s = reportError(s, id, "Wrong duty", "2027-02-08");
    expect(verdict(s).verdict).toBe("stopped");
    // 462 went out unread, one is the reported one: 461 x 4 min = 30.7 h of the 40 h for Spanish.
    expect(planLanguage("Spanish", s).jobs[0]).toMatchObject({ kind: "reread", letters: 461 });
    expect(planLanguage("Spanish", s).jobs[0].hours).toBeCloseTo(30.73);
    expect(recordFix(s, id, "February prompt")).toMatch(/re-read/);
    s = finishReread(s, id, 5, "2027-02-08");
    expect(verdict(s).verdict).toBe("stopped");
    expect(recordFix(s, id, "June prompt")).toMatch(/new name/);
    s = recordFix(s, id, "February prompt") as State;
    expect(verdict(s)).toMatchObject({ verdict: "read", missing: 149 });
    s = logReads(s, id, { letters: 149, serious: 0, qualified: true, note: "" }, "2027-02-15");
    expect(verdict(s).verdict).toBe("spot");
  });
  it("a second report on a stopped stream changes nothing", () => {
    const s = reportError(start(), id, "Wrong duty", "2027-02-08");
    expect(reportError(s, id, "Again", "2027-02-08")).toBe(s);
  });
  it("cannot go back to a version that was in use before", () => {
    expect(changeVersion(start(), STREAMS[1].id, "june PROMPT")).toMatch(/new name/);
  });
});

it("the sample opens with every kind of decision and three languages short of hours", () => {
  const s = start();
  const count = (v: string) => decisionsOf(s).filter((d) => d.verdict === v).length;
  expect([count("spot"), count("read"), count("hand"), count("stopped")]).toEqual([2, 9, 1, 0]);
  // Spanish: 40 h - 1.93 h spot check - 11 h - 24 h leave 184 minutes, 61 of 400 reminders at 3 min.
  // Chinese: 14 h - 1.45 h leave 753 min, 21 of 25 decisions by hand at 35 min, then 18 min for 6 of 90 reminders.
  // Creole: 8 h - 6.75 h leave 75 min, 10 of 70 letters at 7 min, then 1 of 40 at 3 min.
  const waiting = Object.keys(s.settings.hours).map((l) => [l, planLanguage(l, s).waiting]);
  expect(waiting).toEqual([["Spanish", 339], ["Vietnamese", 0], ["Chinese", 88], ["Haitian Creole", 99]]);
});

it("a fixed text for one letter shrinks the pile", () => {
  const s = setTemplate(start(), STREAMS[7].id, "planned");
  const all = (x: State) => Object.keys(x.settings.hours).reduce((n, l) => n + planLanguage(l, x).waiting, 0);
  // 339 + 0 + 88 + 99, of 1720 letters a week.
  expect([all(start()), start().streams.reduce((n, x) => n + x.volume, 0), all(s)]).toEqual([526, 1720, 500]);
  expect(planLanguage("Haitian Creole", s).waiting).toBeLessThan(planLanguage("Haitian Creole", start()).waiting);
  expect(setTemplate(s, STREAMS[7].id, null).templates).toEqual({});
});

it("the record for a partner names every letter of that partner and no other", () => {
  const t = recordText(start(), "Harlow County");
  expect(t).toContain("Interview appointment, Spanish (260 a week)");
  expect(t).not.toContain("Library news");
  expect(t).toContain("1.5%");
  // The data says what readers found. It does not say that a letter was checked or corrected before it went out.
  expect(t).not.toMatch(/corrected them|Sent after/);
});

describe("a reload", () => {
  const box = () => { const m: Record<string, string> = {}; return { getItem: (k: string) => m[k] ?? null, setItem: (k: string, v: string) => { m[k] = v; } }; };
  it("brings the work back", () => {
    const b = box();
    const s = reportError(start(), id, "Wrong duty", "2027-02-08");
    save(b, s);
    expect(load(b)).toEqual(s);
  });
  it.each(["", "{", "null", "[]", '{"streams":[{}]}', '{"streams":[],"reads":[],"incidents":[],"templates":{},"settings":{}}'])("%j starts over with the sample", (raw) => {
    expect(load({ getItem: () => raw })).toEqual(start());
  });
});
