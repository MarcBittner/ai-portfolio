import { expect, it } from "vitest";
import { bookTotals, ledger } from "./books";
import { START } from "./defaults";
import { sortLog, type Data } from "./engine";

it("moves the cost with the hours and keeps the total", () => {
  const data: Data = {
    people: [{ name: "Ann", skill: "Dev", hours: 32, kind: "employee", rate: 100, until: 13 }, { name: "Bo", skill: "Dev", hours: 32, kind: "contractor", rate: 150, until: 13 }],
    items: [{ code: "E1", name: "One", state: "open", live: null, must: false, due: 5, value: 0, minWeeks: 1, after: null, needs: {} }],
    log: [
      { week: 1, person: "Ann", charged: "E1", ticket: "", type: "incident", about: "", hours: 10 },
      { week: 1, person: "Bo", charged: "E1", ticket: "", type: "build", about: "", hours: 20 },
      { week: 1, person: "Bo", charged: "RUN", ticket: "", type: "build", about: "", hours: 2 },
    ],
  };
  const rows = ledger(data, sortLog(data, START));
  expect(rows.map((r) => [r.code, r.charged, r.sorted, r.chargedCost, r.sortedCost])).toEqual([
    ["RUN", 2, 10, 300, 1000], ["E1", 30, 20, 4000, 3000], ["NONE", 0, 2, 0, 300],
  ]);
  expect(bookTotals(rows, { ...START, runBudget: 800, changeBudget: 4000 })).toEqual([
    { book: "run", budget: 800, charged: 300, sorted: 1000, gap: 200 },
    { book: "change", budget: 4000, charged: 4000, sorted: 3300, gap: -700 },
  ]);
});
