import { expect, test } from "vitest";
import type { Counts, Note, Replay, Sent } from "./api";
import { headline, repairLine, sortNotes } from "./view";

const counts = (c: Partial<Counts>): Counts => ({ right: 0, wrong_patient: 0, wrong_visit: 0, refused: 0, held: 0, unchecked: 0, ...c });
const replay = (c: Partial<Counts>, accepted: number, total: number) => ({ run: { counts: counts(c), accepted, total } }) as Replay;

test("the headline tells accepted from right", () => {
  expect(headline(replay({ right: 14, wrong_patient: 3, wrong_visit: 3, held: 8 }, 20, 28))).toBe("The EHR accepted 20 of 28 notes. 6 of them are on the wrong visit, 3 in another patient's chart.");
  expect(headline(replay({ right: 1, held: 1 }, 1, 2))).toBe("The EHR accepted 1 of 2 notes. None is misfiled.");
  expect(headline(replay({ right: 25, wrong_patient: 1, held: 2 }, 26, 28))).toBe("The EHR accepted 26 of 28 notes. 1 of them is in another patient's chart.");
  expect(headline(replay({ unchecked: 2 }, 2, 2))).toContain("Nobody has checked");
});

test("wrong notes come first, then by number", () => {
  const n = (id: string, outcome: string) => ({ id, outcome }) as Note;
  expect(sortNotes([n("N10", "right"), n("N9", "held"), n("N10", "wrong_visit"), n("N2", "wrong_visit")]).map((x) => x.id)).toEqual(["N2", "N10", "N9", "N10"]);
});

test("a lost line names the message without an answer", () => {
  const sent = { stopped: true, counts: { confirmed: 3, unknown: 1, waiting: 14, refused: 0 }, messages: [..."cccu"].map((s) => ({ status: s === "u" ? "unknown" : "confirmed" })) };
  expect(repairLine(sent as unknown as Sent, 18)).toBe("The line was lost. 3 confirmed, message 4 got no answer, 14 not sent.");
  expect(repairLine(null, 0)).toBe("No message to send.");
});
