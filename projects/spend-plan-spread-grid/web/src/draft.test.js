import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { findBreaks } from "./check.js";
import { parseCsv, toCsv } from "./csv.js";
import { changedCells, describeEntry, replay } from "./draft.js";
import { parseEntry } from "./entry.js";
import { readCommitments } from "./feed.js";
import { options } from "./merge.js";
import { makePlan } from "./plan.js";

const shared = JSON.parse(readFileSync("../tests/rule_cases.json", "utf8"));

/** @param {any} cells */
const grid = (cells, n = 2) => {
  const out = Array.from({ length: n }, () => Array(12).fill(0));
  for (const [k, v] of Object.entries(cells)) out[k.split(",")[0]][k.split(",")[1]] = v;
  return out;
};
const sharedPlan = (allotments) =>
  makePlan({ lines: shared.lines, values: grid(shared.published), obligated: grid(shared.held), committed: grid({}), allotments, closed: shared.closed });

describe("the screen answers the shared rule cases like the server", () => {
  const all = [
    ...shared.cases.map((c) => [c.name, c, shared.allotments]),
    ...shared.already_over.cases.map((c) => [c.name, c, shared.already_over.allotments]),
  ];
  it.each(all)("%s", (_, c, allotments) => {
    expect(findBreaks(sharedPlan(allotments), grid({ ...shared.published, ...c.set }).flat())).toEqual(c.breaks);
  });
});

describe("what a planner may type", () => {
  it.each([
    ["17200000", "set", 17200000], ["$17,200,000", "set", 17200000], ["17.2m", "set", 17200000], ["450K", "set", 450000],
    ["-1,200,000", "add", -1200000], ["−1.2m", "add", -1200000], ["+500k", "add", 500000], ["-5%", "pct", -5], ["+2.5 %", "pct", 2.5],
    ["0", "set", 0],
  ])("%s", (text, op, amount) => expect(parseEntry(text)).toEqual({ op, amount }));
  it.each(["", "abc", "1.2.3", "1,20", "5%", "--5", "1e9", "-150%", "9999999999999", "12.345"])("refuses %s", (text) =>
    expect(parseEntry(text)).toHaveProperty("error"));
});

/** One office, two lines, Oct closed. Year allotment 900 against 1,000 planned. */
const base = (over = {}) =>
  makePlan({
    lines: [["A", "p", "travel"], ["A", "p", "contract"]],
    values: grid({ "0,0": 100, "0,3": 300, "1,5": 200, "1,8": 400 }),
    obligated: grid({ "0,0": 100 }),
    committed: grid({}),
    allotments: { A: [500, 800, 900, 900] },
    closed: 1,
    revision: 1,
    ...over,
  });
const cut = { id: 1, kind: "amount", path: ["A"], period: "FY", op: "add", amount: -100 };

describe("draft entries", () => {
  it("replays entries in order, each on the result of the one before", () => {
    // Open cells 300/200/400 give up 100: 266.67, 177.78, 355.56 -> 267, 178, 355 (the closest remainders win)
    const once = replay(base(), [cut]);
    expect([once.values[3], once.values[17], once.values[20]]).toEqual([267, 178, 355]);
    const twice = replay(base(), [cut, { ...cut, id: 2, period: "M3", op: "set", amount: 200 }]);
    expect([twice.values[3], twice.values[17], twice.values[20]]).toEqual([200, 178, 355]);
  });
  it("a lock holds for the entries after it, until it is lifted", () => {
    const lock = { id: 0, kind: "lock", path: ["A", "p", "travel"], period: "FY", on: true };
    expect(replay(base(), [lock, cut]).values[3]).toBe(300);
    expect(replay(base(), [cut, lock]).values[3]).toBe(267);
    expect(replay(base(), [lock, { ...lock, id: 9, on: false }, cut]).values[3]).toBe(267);
  });
  it("skips an entry that no longer fits and keeps the rest", () => {
    const deep = { ...cut, id: 2, period: "Q2", op: "set", amount: 10 };
    const r = replay(base({ committed: grid({ "0,3": 250 }) }), [cut, deep]);
    expect(r.outcomes.map((o) => o.ok)).toEqual([true, false]);
    expect(r.outcomes[1].reachable).toBe(250);
    expect(r.values[3]).toBe(267);
  });
  it("describes itself for the change note", () => {
    expect(describeEntry(cut)).toBe("A, full year: −$100");
    expect(describeEntry({ ...cut, path: [], period: "M3", op: "pct", amount: -5 })).toBe("All offices, Jan: −5%");
  });
});

describe("a second analyst publishes first", () => {
  // The contract moves 300 from June to March and is committed there: March 200 -> 500, June 400 -> 100.
  const latest = base({
    revision: 2,
    values: grid({ "0,0": 100, "0,3": 300, "1,5": 500, "1,8": 100 }),
    committed: grid({ "1,5": 500 }),
    allotments: { A: [500, 900, 900, 900] },
  });
  const [again, merged, mine] = options(base(), latest, [cut]);

  it("keeping my cells puts March 322 below the commitment", () => {
    expect(mine.values[17]).toBe(178);
    expect(mine.breaks).toContainEqual({ kind: "held", line: 1, month: 5, amount: 322 });
  });
  it("a cell by cell merge has no cell in dispute left, and is still 67 over the year", () => {
    // Only January is mine alone: 100 + 267 + 500 + 100 = 967 against 900.
    expect(merged.contested).toBe(2);
    expect(merged.total).toBe(967);
    expect(merged.open).toContainEqual({ office: "A", quarter: 3, amount: 67 });
    expect(merged.lost).toBe(67);
  });
  it("replaying the entry finds the 100 in what is still free", () => {
    expect(again.breaks).toEqual([]);
    expect(again.open).toEqual([]);
    expect(again.total).toBe(900);
    expect(again.values[17]).toBe(500);
    expect([again.values[3], again.values[20]]).toEqual([225, 75]);
  });
});

describe("own lines", () => {
  const months = "Oct,Nov,Dec,Jan,Feb,Mar,Apr,May,Jun,Jul,Aug,Sep";
  const head = `Office,Program,Object class,Measure,${months}\n`;
  const zeros = Array(11).fill(0).join(",");
  it("goes out and comes back the same", () => {
    const p = base({ committed: grid({ "0,3": 7 }) });
    const back = parseCsv(toCsv(p, p.values), p.closed);
    expect(back.errors).toEqual([]);
    expect(back.plan).toMatchObject({ lines: p.lines, values: p.values, held: p.held, allotments: p.allotments, closed: 1 });
  });
  it("groups lines, reads quotes and thousands", () => {
    const r = parseCsv(`${head}A,p,x,Plan,"$1,000",${zeros}\nB,p,x,Plan,5,${zeros}\nA,"p, two",x,Plan,7,${zeros}`, 0);
    expect(r.plan.lines).toEqual([["A", "p", "x"], ["A", "p, two", "x"], ["B", "p", "x"]]);
    expect(r.plan.values[0]).toBe(1000);
  });
  it("reads a tab separated paste from a spreadsheet", () => {
    const text = `${head}A,p,x,Plan,5,${zeros}`.replaceAll(",", "\t");
    expect(parseCsv(text, 0).plan.values[0]).toBe(5);
  });
  it.each([
    ["", "header"],
    ["a,b,c\n1,2,3", "header"],
    [`${head}A,p,x,Plan,ten,${zeros}`, "Row 2"],
    [`${head}A,p,x,Plan,-5,${zeros}`, "Row 2"],
    [`${head}A,p,x,Plan,1.5,${zeros}`, "Row 2"],
    [`${head}A,p,x,Plan,1`, "Row 2"],
    [`${head}A,p,x,Guess,1,${zeros}`, "Row 2"],
    [`${head}A,p,x,Plan,1,${zeros}\nA,p,x,Plan,1,${zeros}`, "Row 3"],
    [`${head}A,p,x,Committed,1,${zeros}`, "no Plan row"],
    [`${head}Z,,,Allotment,1,${zeros}\nA,p,x,Plan,1,${zeros}`, "Z"],
    [`${head}=SUM(A1),p,x,Plan,1,${zeros}`, "Row 2"],
    [`${head}A,p,x,Plan,"1,${zeros}`, "quote"],
  ])("refuses %j with a reason", (text, reason) => {
    const r = parseCsv(text, 0);
    expect(r.plan).toBeNull();
    expect(r.errors.join(" ")).toContain(reason);
  });
});

describe("the commitments feed", () => {
  const xml = (inner, rev = 1) => `<commitments epoch="e" revision="${rev}">${inner}</commitments>`;
  const line = `<line id="1" office="A &amp; B" program="p" objectClass="c"><month n="5" obligated="10" committed="4"/></line>`;
  it("joins amounts to lines", () => {
    const f = readCommitments(xml(line), 2);
    expect([f.obligated[1][5], f.committed[1][5], f.revision]).toEqual([10, 4, 1]);
  });
  it.each([["cut off", "<commitments><line"], ["an error page", "<html></html>"], ["a line that is not in the plan", xml(line.replace('id="1"', 'id="9"'))],
    ["an amount that is not a number", xml(line.replace("10", "ten"))]])("refuses %s", (_, text) =>
    expect(() => readCommitments(text, 2)).toThrow());
});

it("lists only what changed", () => {
  const p = base();
  expect(changedCells(p, replay(p, [cut]).values)).toEqual([[0, 3, 267], [1, 5, 178], [1, 8, 355]]);
});
