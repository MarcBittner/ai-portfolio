import { expect, it } from "vitest";
import { STANDARD } from "./engine";
import { loadFiles, SAMPLES } from "./files";
import { type Choices, diagnose, findRules, goLive } from "./search";
import { explain, fixLabel, goLiveFile, note } from "./words";

const s = SAMPLES.fernway;
const book = loadFiles(s.usage, s.contracts, s.november).book!;

it("asks one question per open point, then states the agreed list", () => {
  const found = findRules(book, STANDARD, {});
  const why = (a: string) => diagnose(book, found.rules, a).map((c) => explain(c, book.contracts.get(a)!));
  const asks = note("Fernway", book, found, goLive(book, found, {}), {}, why);
  expect(asks.match(/^\d\. /gm)).toHaveLength(5);
  expect(asks).toContain("Harrow Dental: our total is $6.70 higher. The old invoices use a discount of 15%. The contract file says 10%.");
  expect(asks).toContain("Ostrava Print: our total is $37.19 higher. We found no single reason.");

  const settled = findRules(book, STANDARD, { fee: "thirty" });
  const choices: Choices = {
    "Harrow Dental": { kind: "fix", fix: { discount: 1500 } }, "Pinecrest Tutors": { kind: "hold" },
    "Ostrava Print": { kind: "hold" }, "Lumen Courier": { kind: "ours", difference: -1224 },
  };
  const status = goLive(book, settled, choices);
  expect(note("Fernway", book, settled, status, choices, why)).toContain("22 accounts of Fernway can be billed");
  expect(goLiveFile("Fernway", settled.rules, status, choices)).toMatchObject({
    account_changes: { "Harrow Dental": { discount_pct: 15 } },
    accepted_differences_cents: { "Lumen Courier": -1224 },
    stay_on_old_system: ["Ostrava Print", "Pinecrest Tutors"],
  });
});

it("names the change on the button", () => {
  expect(fixLabel({ discount: 1500 })).toBe("Change discount to 15%");
  expect(fixLabel({ start: "2026-11-04" })).toBe("Change start to 4 November 2026");
});
