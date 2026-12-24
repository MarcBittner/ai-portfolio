import { describe, expect, it } from "vitest";
import { answer, askReading, batchOf, choose, confirm, confirmClean, findingsOf, keep, load, minutes, nextLine, nextStep, progress, questions, sampleDesk, save, send, waits, write, type Desk } from "./desk";
import { ruleEdit } from "./engine/check";

const edit = (d: Desk, id: number) => confirm(write(d, id, ruleEdit(batchOf(d), id - 1).text), id);

describe("the guided path", () => {
  it("runs from first edit to a finished batch", () => {
    let d = sampleDesk("de-DE");
    expect(nextLine(d, 0)).toBe(2);
    d = edit(d, 2);
    d = confirmClean(d);
    // Clean at the start: 1 3 5 6 7 8 10 12 13 17, and line 2 by hand. Of these 3 6 8 10 13 17 hang on the question.
    expect(progress(d)).toMatchObject({ confirmed: 11, provisional: 6, withFindings: 6, questions: 1 });
    const q = questions(d)[0];
    d = send(d, q);
    expect(questions(d)[0].status).toBe("sent");
    d = answer(d, questions(d)[0], q.entryIds[0], { base: "KI-Sicherheit", gender: "f" });
    const r = questions(d)[0].report!;
    expect(r.reopened).toEqual([3, 6, 8]);
    expect(r.alsoOpen).toEqual([9, 16]);
    // Lines 3 (8 words), 6 (12) and 8 (9).
    expect(r.reopenedWords).toBe(29);
    expect(progress(d).questions).toBe(0);
    for (const id of [3, 6, 8, 4, 9, 11, 14, 16]) d = edit(d, id);
    expect(nextLine(d, 16)).toBe(15);
    d = confirm(choose(d, 15, "training", batchOf(d).entries[1].id), 15);
    expect(d.lines[14].confirmed).toBe(false); // staff training needs another word
    d = edit(d, 15);
    expect(d.lines[14].target).toBe("Nach dem Vorfall wurde die Schulung für zwei Tage unterbrochen.");
    expect(progress(d)).toMatchObject({ confirmed: 17, provisional: 0, withFindings: 0, questions: 0 });
    expect(nextLine(d, 0)).toBeNull();
  });
  it("a question about one line lets the work go on and brings the line back if the guess was wrong", () => {
    let d = sampleDesk("de-DE");
    const [model, staff] = batchOf(d).entries.slice(0, 2).map((e) => e.id);
    d = confirm(askReading(d, 15, "training", [model, staff]), 15);
    expect(d.lines[14].confirmed).toBe(true);
    expect(waits(d)(d.lines[14])).toBe(true);
    const q = questions(d).find((x) => x.kind === "reading")!;
    expect(q.text).toContain("“Training” or “Schulung”");
    const right = answer(d, q, model, { base: "" });
    expect(right.lines[14].confirmed).toBe(true);
    expect(waits(right)(right.lines[14])).toBe(false);
    const wrong = answer(d, q, staff, { base: "" });
    expect(wrong.lines[14]).toMatchObject({ confirmed: false, reopened: "“training” here means teaching staff" });
  });
  it("one word for both closes the question and nothing comes back", () => {
    let d = confirmClean(sampleDesk("de-DE"));
    const before = progress(d).confirmed;
    const q = questions(d)[0];
    d = answer(d, q, q.entryIds[0], { base: "Sicherheit", gender: "f" });
    expect(progress(d)).toMatchObject({ confirmed: before, provisional: 0, questions: 0 });
    expect(questions(d)[0].answer).toBe("Both terms stay “Sicherheit”.");
  });
});

describe("limits of a confirmation", () => {
  it("refuses a line with a finding, and drops the mark when the text changes", () => {
    let d = sampleDesk("de-DE");
    expect(confirm(d, 2).lines[1].confirmed).toBe(false);
    d = confirm(d, 1);
    expect(write(d, 1, d.lines[0].target).lines[0].confirmed).toBe(true);
    expect(write(d, 1, d.lines[0].target + "!").lines[0].confirmed).toBe(false);
  });
  it("keeps a finding with a reason only for the same wording", () => {
    let d = sampleDesk("de-DE");
    expect(keep(d, 4, findingsOf(d, 4)[0], "  ")).toBe(d);
    d = keep(d, 4, findingsOf(d, 4)[0], "client wish");
    expect(findingsOf(d, 4)).toEqual([]);
    expect(findingsOf(write(d, 4, d.lines[3].target + " "), 4)).toHaveLength(1);
  });
});

describe("pace and storage", () => {
  it("turns words into minutes of the day", () => {
    expect(minutes(3800, 3800)).toBe(480);
    expect(minutes(29, 3800)).toBe(4); // 29 / 3800 * 480 = 3.66
    expect(minutes(29, 0)).toBe(0);
  });
  it("survives a reload, broken data and a browser without storage", () => {
    const box: Record<string, string> = {};
    const store = { getItem: (k: string) => box[k] ?? null, setItem: (k: string, v: string) => { box[k] = v; } };
    const d = confirmClean(sampleDesk("ja-JP"));
    expect(save(store, { locale: "ja-JP", pace: 3000, desks: { "ja-JP": d } })).toBe(true);
    expect(load(store).desks["ja-JP"]).toEqual(d);
    for (const bad of ["{", "null", '{"locale":"xx"}', '{"locale":"de-DE","desks":{"de-DE":{"lines":[{}]}}}']) {
      expect(load({ getItem: () => bad }).desks).toEqual({});
    }
    expect(save({ setItem: () => { throw new Error("full"); } }, load(store))).toBe(false);
  });
});

it("names the next step until the batch is finished", () => {
  let d = sampleDesk("de-DE");
  expect(nextStep(d)).toMatchObject({ text: "Start here: in line 2, press Suggest an edit.", at: 2 });
  d = edit(d, 2);
  expect(nextStep(d)!.text).toContain("Confirm all clean lines");
  d = confirmClean(d);
  expect(nextStep(d)!.text).toContain("Send question");
  d = send(d, questions(d)[0]);
  expect(nextStep(d)!.text).toContain("Receive this answer");
  const q = questions(d)[0];
  d = answer(d, q, q.entryIds[0], { base: "KI-Sicherheit", gender: "f" });
  expect(nextStep(d)!.at).toBe(3);
  for (const id of [3, 6, 8, 4, 9, 11, 14, 16]) d = edit(d, id);
  expect(nextStep(d)!.text).toBe("Next: settle line 15.");
  d = edit(choose(d, 15, "training", batchOf(d).entries[1].id), 15);
  expect(nextStep(d)).toBeNull();
});
