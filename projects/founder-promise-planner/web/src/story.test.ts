import { expect, it } from "vitest";
import { advanceWeek, best, compare, options, schedule, shortage, slip, solve } from "./engine";
import { SAMPLE } from "./sample";
import type { Plan } from "./types";
import { answerText, decisionNote, holdsText, logLine, shortageText, whyText } from "./view";

// The walk a visitor is guided through, with the numbers the page and the README show.
const asked: Plan = { ...SAMPLE, promises: [...SAMPLE.promises, { id: "new", customer: "Bramble Pharma", date: "2027-01-27", worth: 180000,
  signed: false, needs: ["history", "signon", "export", "audit"].map((piece) => ({ piece })) }] };

it("the sample holds before the new promise", () => {
  // 22 January is working day 15: 15 * 4 / 5 = 12 available. Work due: 3 + 1.5 + 2.5 + 4 = 11.
  expect(holdsText(SAMPLE, solve(SAMPLE)!)).toBe("The tightest date is Fri 22 Jan: 11 build days of work due, 12 available, 1 to spare.");
});

it("the new promise breaks it, and the reason is the payback, not a customer date", () => {
  expect(solve(asked)).toBeNull();
  expect(shortageText(asked, shortage(asked)!)).toBe("Every customer date can be met, but only with shortcuts and hand work that cannot be "
    + "repaid by Fri 2 Apr: at least 52.3 build days are needed, 49 are available.");
  expect(best(asked)!.kept.map((p) => p.customer)).not.toContain("Oakfell Freight");
});

it("the first answer repairs it and the note says so", () => {
  const answers = options(asked), first = answers[0];
  expect(answerText(asked, first).title).toBe('Tell Bramble Pharma: yes to Wed 27 Jan, and "Nightly export to the customer" on Tue 2 Feb');
  // One of four parts, 4 working days late: 180000 / 4 / 52 * 0.8 = 692.
  expect(Math.round(first.price)).toBe(692);
  expect(answers.map((a) => a.kind)).toEqual(["part", "part", "part", "move", "move", "move", "hands", "door"]);
  // 52.3 is the least work that meets each customer date; the later export needs no evening hand work and no replacement.
  expect(whyText(asked, first)).toBe("Why it fits: 48.2 build days of work instead of 52.3, and 49 are available. "
    + 'Nightly export to the customer: "Scheduled, retried and checked" instead of "Engineer starts it each evening". '
    + 'Shipments matched across carriers: "Exact match on the reference number" instead of "Scored match, doubtful pairs go to a person".');
  const s = solve(first.plan)!;
  const note = decisionNote(first.plan, s, schedule(first.plan, s), [logLine(asked, first)]);
  expect(note).toContain("Then Nightly export to the customer by Tue 2 Feb.");
  expect(note).toContain("Filter by customer in the code. Replaced by Fri 2 Apr, 7 days.");
  expect(note).toContain('Not "Add it after launch"');
  expect(compare(first.plan, "apart", "proper")).toMatchObject({ breaks: "2027-04-02" });
});

it("one slipped day breaks it again, and there is a new answer", () => {
  const plan = options(asked)[0].plan;
  const late = slip(plan, schedule(plan, solve(plan)!)[0]);
  expect(solve(late)).toBeNull();
  expect(answerText(late, options(late)[0]).title).toContain('"Nightly export to the customer" on Wed 17 Feb');
});

it("weeks that go as planned never break the plan, and every shortcut is replaced by the end", () => {
  let plan = options(asked)[0].plan;
  for (let week = 0; week < 12; week++) {
    const s = solve(plan);
    expect(s, `week ${week + 1}`).not.toBeNull();
    plan = advanceWeek(plan, schedule(plan, s!));
  }
  const last = solve(plan)!;
  expect(last.picks.filter((p) => p.payback > 0).map((p) => p.piece.id)).toEqual(["match"]);
  plan = advanceWeek(plan, schedule(plan, last));
  expect(plan.pieces.filter((p) => p.done !== "proper").map((p) => p.id)).toEqual(["signon"]);
});
