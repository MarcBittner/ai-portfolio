import { describe, expect, it } from "vitest";
import { parseCsv, parseDate, parseFte, parseMoney, readAll } from "../src/core/read";
import { HEAD, texts } from "./helpers";

describe("dates", () => {
  it.each([
    ["12/04/2021", "2021-04-12"], ["7 Feb 22", "2022-02-07"], ["3 July 2023", "2023-07-03"], ["2026-02-27", "2026-02-27"],
    ["2026-03-06T02:12:00Z", "2026-03-06"], ["45110", "2023-07-03"],
  ])("%s reads as %s", (raw, iso) => expect(parseDate(raw)).toBe(iso));
  it.each(["31/02/2024", "03/25/2025", "soon", "12"])("%s is refused, not guessed", (raw) => expect(parseDate(raw)).toBeNull());
});

describe("amounts", () => {
  it.each([["$92,000", 92000], ["85k", 85000], ["57000.00", 57000]])("%s", (raw, n) => expect(parseMoney(raw)).toBe(n));
  it.each(["92000 + super", "TBC", "-5"])("%s is refused", (raw) => expect(parseMoney(raw)).toBeNull());
  it("reads part time three ways", () => expect([parseFte("0.6"), parseFte("60%"), parseFte("3 days")]).toEqual([0.6, 0.6, 0.6]));
  it("refuses more than full time", () => expect(parseFte("38")).toBeNull());
});

describe("files", () => {
  it("reads quotes, line breaks in quotes, semicolons and a byte order mark", () => {
    expect(parseCsv('\uFEFFa,b\r\n"x, ""y""","1\n2"\r\n')).toEqual([{ line: 1, cells: ["a", "b"] }, { line: 2, cells: ['x, "y"', "1\n2"] }]);
    expect(parseCsv("a;b\n1,5;2")[1].cells).toEqual(["1,5", "2"]);
  });
  it("names the missing column and keeps nothing", () => {
    const r = readAll({ ...texts({}), payroll: "Emp No,Surname\n1,X" });
    expect(r.data).toBeUndefined();
    expect(r.errors.join(" ")).toMatch(/Payroll export.*given names.*commenced/i);
  });
  it("points at the line of a value it cannot read", () => {
    const r = readAll(texts({ payroll: ["7,DOE,Ann,a@x.example,1,Permanent,31/02/2024,,90000,1"] }));
    expect(r.data!.problems).toEqual([expect.objectContaining({ file: "payroll", line: 2, text: expect.stringContaining("31/02/2024") })]);
  });
  it("says so when a file has a heading and no rows for divisions", () => {
    expect(readAll({ ...texts({}), divisions: HEAD.divisions }).errors.join()).toMatch(/no rows/);
  });
  it("refuses two rows with the same employee number", () => {
    const row = (n: string) => `7,${n},Ann,a@x.example,1,Permanent,1 Feb 2024,,90000,1`;
    expect(readAll(texts({ payroll: [row("DOE"), row("ROE")] })).errors.join()).toMatch(/7.*twice/);
  });
});
