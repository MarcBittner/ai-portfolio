import { describe, expect, it } from "vitest";
import { parseTable, toCsv } from "../src/lib/csv";
import { parseWhen, show } from "../src/lib/dates";
import { emptyDesk, loadFile } from "../src/lib/desk";
import { decode } from "../src/lib/decode";
import { readTable } from "../src/lib/systems";
import { csv, desk } from "./helpers";
import { analyse } from "../src/lib/desk";

describe("reading exports", () => {
  it("handles quotes, line breaks in cells, CRLF, BOM, semicolons and the PowerShell type line", () => {
    const t = parseTable('\uFEFF#TYPE Some.Object\r\nA;B\r\n"x;""1""";"two\r\nlines"\r\n;\r\nlast;row');
    expect(t.rows).toEqual([{ a: 'x;"1"', b: "two\nlines" }, { a: "last", b: "row" }]);
    expect(t.lines).toEqual([3, 6]);
  });
  it("round-trips", () => {
    const t = parseTable('A,B\n"x,1","q""q"');
    expect(parseTable(toCsv(t)).rows).toEqual(t.rows);
  });
  it("reports an unclosed quote and missing columns by name", () => {
    expect(() => parseTable('A,B\n"x,1')).toThrow(/quote/);
    expect(() => readTable("care", "Username,Email\na,b")).toThrow(/Status/);
    expect(() => readTable("care", "")).toThrow(/empty/i);
    expect(() => readTable("care", "<html><body>Sign in</body></html>")).toThrow(/Username/);
  });
  it("a bad file leaves the desk as it was", () => {
    const d = desk({});
    expect(() => loadFile(d, "hr", { name: "x", text: "nope", takenAt: 0 })).toThrow();
    expect(d.files.hr!.name).toBe("hr.csv");
  });
  it("reads UTF-16 files from Windows", () => {
    const s = "A,B\né,2";
    const le = new Uint8Array([0xff, 0xfe, ...[...s].flatMap((c) => [c.charCodeAt(0) & 255, c.charCodeAt(0) >> 8])]);
    expect(decode(le)).toBe(s);
    expect(decode(new TextEncoder().encode(s))).toBe(s);
  });
  it("reads the date shapes these exports use, and refuses to guess", () => {
    const d = Date.UTC(2026, 10, 6, 17, 0);
    for (const s of ["2026-11-06 17:00", "2026/11/06 17:00:00", "11/6/2026 5:00 PM", "2026-11-06T17:00"]) expect(parseWhen(s)).toBe(d);
    expect(show(d)).toBe("6 Nov 2026 17:00");
    for (const s of ["", "Never logged in", "31/12/2026", "2026-02-30", "soon"]) expect(parseWhen(s)).toBeNull();
  });
  it("a last day without a time runs to the end of that day", () => {
    const d = desk({ hr: ["E1,Kim,,Rowe,kim@x.example,,Terminated,Voluntary,2026-11-06,T,Closed"] });
    expect(analyse(d).leavers[0].person.lastDay).toBe(Date.UTC(2026, 10, 6, 23, 59));
  });
  it("two people with one employee ID are reported, not merged", () => {
    const l = "E1,Kim,,Rowe,kim@x.example,,Terminated,Voluntary,2026-11-06,T,Closed";
    expect(() => loadFile(emptyDesk("own"), "hr", { name: "h", text: csv("hr", l, l), takenAt: 0 })).toThrow(/E1/);
  });
});

describe("file fingerprint", () => {
  it("matches a reference implementation, also across block boundaries", async () => {
    const { createHash } = await import("node:crypto" as string);
    const { sha256 } = await import("../src/lib/sha256");
    for (const n of [0, 3, 55, 56, 63, 64, 119, 120, 1000]) expect(sha256("é".repeat(n))).toBe(createHash("sha256").update("é".repeat(n)).digest("hex"));
  });
});
