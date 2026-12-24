import { describe, expect, it } from "vitest";
import { type Data, evaluate, openIncidents, releaseNote, requestCsv } from "./advice";
import { day } from "./dates";
import { readWarehouse, readWaves, writeWaves } from "./files";
import { loadAll } from "./load";
import { type Decisions, NO_DECISIONS } from "./reconcile";
import { DEFAULT_RULES } from "./rules";
import { SAMPLE_DATE, sampleFiles } from "./sample";

const files = sampleFiles();
const { data } = loadAll(files, day(SAMPLE_DATE)!);
const board = (d: Partial<Decisions> = {}, pins = {}, over: Partial<Data> = {}) => evaluate({ ...data, ...over }, DEFAULT_RULES, { ...NO_DECISIONS, ...d }, pins);
const ids = (ws: { id: string }[]) => ws.map((w) => w.id);

describe("the sample, as the README tells it", () => {
  it("proves 264 of 385 and holds one promised wave", () => {
    const b = board();
    const m = Object.values(b.stock.models);
    expect(m.reduce((s, x) => s + x.reported, 0)).toBe(385);
    expect(m.reduce((s, x) => s + x.usable, 0)).toBe(264);
    expect(ids(b.release)).toEqual(["Golf North", "City recreation"]);
    expect(ids(b.held.map((h) => h.wave))).toEqual(["Service crews"]);
    expect(ids(b.onTotal.release)).toEqual(["Golf North", "Service crews"]);
    // P60: 40 + 55 wanted, 100 proven less 29 kept leaves 71
    expect(b.onTotal.short).toBe(24);
    expect(b.plan.cost).toBe(27400);
  });

  it("finds that two fixes together beat either alone", () => {
    const b = board();
    expect(b.fixes.map((f) => [f.kind, f.units, f.fee, f.saves])).toEqual([["firmware", 31, 124, 12300], ["key", 34, 476, 0], ["inspect", 33, 297, 12300]]);
    expect(b.best).toEqual({ kinds: ["firmware", "key"], fee: 600, cost: 9600 });
    const after = board({ fixes: ["firmware", "key"] });
    expect(after.plan.cost).toBe(9600);
    expect(after.plan.weeks["Summer camps"]).toBe(3);
  });

  it("prices the early start of Service crews at $9,100, paid by two other waves", () => {
    const b = board({}, { "Service crews": 1 });
    // Golf North 4 weeks x 2,400 + City recreation 5 x 1,100 + Laundry 4 x 900 + Summer camps 10,000 + 6 x 1,300
    expect(b.plan.cost).toBe(36500);
    expect(b.plan.weeks).toMatchObject({ "Golf North": 5, "City recreation": 7 });
  });

  it("drops the advice when the reason for it goes away", () => {
    const soon = data.inbound.map((o) => ({ ...o, week: 1, units: 500 }));
    expect(board({}, {}, { inbound: soon }).best.kinds).toEqual([]);
  });
});

it("a stolen terminal stays an open case until it is blocked", () => {
  const [first] = openIncidents(board(), NO_DECISIONS);
  expect(first.findings[0].code).toBe("flagged-trading");
  const d = { ...NO_DECISIONS, blocked: [first.serial] };
  expect(ids(openIncidents(board(d), d).map((u) => ({ id: u.serial })))).not.toContain(first.serial);
  expect(releaseNote(data, board(d), d)).toContain(`${first.serial} (P60): ${first.findings[0].text}. Marked as blocked.`);
});

it("the findings file reads back as text and lists damaged lines too", () => {
  const csv = requestCsv(data, board(), NO_DECISIONS);
  expect(csv.split("\n")[0]).toBe("for,serial,model,finding,evidence,what_to_do,status,report_date");
  expect(csv.match(/Serial cannot be read/g)).toHaveLength(4);
});

it("waves survive being written and read again", () => {
  expect(readWaves(writeWaves(data.waves)).data).toEqual(data.waves);
});

it("a corrected warehouse report frees the terminals it proves", () => {
  const fixed = files.warehouse.split("PAY-04").join("PAY-07");
  const b = board({}, {}, { warehouse: readWarehouse(fixed).data });
  expect(b.stock.models.P60.usable).toBe(134);
});

it("copes with nothing on the shelf and no standards", () => {
  const b = board({}, {}, { warehouse: { rows: [], unreadable: [] }, standards: {}, inbound: [] });
  expect(b.release).toEqual([]);
  expect(Object.values(b.plan.weeks).every((w) => w === null)).toBe(true);
});
