import { describe, expect, it } from "vitest";
import { COLUMNS, parseLog, toCsv } from "./log";
import { study } from "./fixtures";

const head = COLUMNS.join(",");
const good = "A1,2026-11-02 09:00,DR-1,XR Chest PA,60,GP,2026-11-02 09:01,2026-11-02 09:05,OK,URGENT,2026-11-02 10:00,2026-11-02 10:10,R1";

describe("reading a log", () => {
  it("reads its own export back unchanged", () => {
    const list = [study(1), study(2, { description: 'XR Chest, "AP"', signed: null, opened: null, reader: "" })];
    expect(parseLog(toCsv(list)).studies).toEqual(list);
  });

  it("takes day-first dates, semicolons, a byte order mark and Windows line ends", () => {
    const row = good.replaceAll(/2026-11-02 (\d\d:\d\d)/g, "02/11/2026 $1").replaceAll(",", ";");
    const r = parseLog(`\uFEFF${head.replaceAll(",", ";")}\r\n${row}\r\n`);
    expect(r.studies[0].acquired).toBe(parseLog(`${head}\n${good}`).studies[0].acquired);
  });

  it("refuses the whole file when a column names a patient", () => {
    const r = parseLog(`${head},patient_name\n${good},Someone`);
    expect(r.refusal).toMatch(/patient_name/);
    expect(r.studies).toEqual([]);
  });

  it("refuses NHS numbers hiding in an innocent column", () => {
    // 943 476 5919 is the published example number with a valid check digit.
    const r = parseLog(`${head}\n${good.replace("A1", "943 476 5919")}`);
    expect(r.refusal).toMatch(/NHS number/);
    expect(parseLog(`${head}\n${good.replace("A1", "9434765918")}`).refusal).toBe("");
  });

  it("names a missing column", () => {
    expect(parseLog(head.replace(",reader", "") + "\n").refusal).toMatch(/reader/);
  });

  it("sets aside impossible rows with the line and the reason, and keeps the rest", () => {
    const r = parseLog([head, good,
      good.replace("A1", "A2").replace("2026-11-02 10:00", "2026-11-02 09:03"),
      good.replace("A1", "A3").replace("2026-11-02 09:00", "2026-13-02 09:00"),
      good, "A5,too,short"].join("\n"));
    expect(r.studies.map((s) => s.id)).toEqual(["A1"]);
    expect(r.problems).toEqual([
      { line: 3, why: "opened before the AI result existed" },
      { line: 4, why: "acquired_at is not a date and time" },
      { line: 5, why: "study A1 appears twice; the first one counts" },
      { line: 6, why: "3 values, expected 13" },
    ]);
  });
});
