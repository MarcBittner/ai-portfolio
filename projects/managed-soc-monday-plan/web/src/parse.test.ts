import { describe, expect, it } from "vitest";
import { readBook, readDays, rows, writeClients, writeTime } from "./parse.ts";
import { SAMPLE } from "./sample.ts";

const HEAD = "id,client,opened,severity,rule,entity,minutes,outcome,picked_up\n";
const alerts = (...lines: string[]) => readBook({ ...SAMPLE, alerts: HEAD + lines.join("\n") });
const good = "A1,Dunmere Physicians,2026-11-02 06:12,High,Rule,WS-1,10,benign,2026-11-02 06:20";

describe("reading tables", () => {
  it("reads the sample without a fault", () => {
    const { book, faults } = readBook(SAMPLE);
    expect(faults).toEqual([]);
    expect(book!.clients).toHaveLength(9);
    expect(book!.logWeek).toBe("2026-11-02");
  });

  it("reads quotes, tabs, semicolons and Windows line ends", () => {
    expect(rows('a,b\r\n"x, ""y""",2\r\n')).toEqual([{ line: 1, cells: ["a", "b"] }, { line: 2, cells: ['x, "y"', "2"] }]);
    expect(rows("a\tb\n1\t2")[1].cells).toEqual(["1", "2"]);
    expect(rows("a;b\n1;2")[1].cells).toEqual(["1", "2"]);
  });

  it("reads Eastern time, UTC and an offset as the same instant", () => {
    const { book } = alerts(good, good.replace("A1", "A2").replace("2026-11-02 06:12", "2026-11-02T11:12:00Z"), good.replace("A1", "A3").replace("2026-11-02 06:12", "2026-11-02T16:42+05:30"));
    expect(new Set(book!.alerts.map((a) => a.opened)).size).toBe(1);
    expect(writeTime(book!.alerts[0].opened)).toBe("2026-11-02 06:12");
  });

  it("names the line and the wrong value", () => {
    const { book, faults } = alerts(good, "A2,Nobody Clinic,2026-13-02 06:12,Urgent,,WS-1,-4,maybe,", good);
    expect(book).toBeNull();
    expect(faults.every((f) => f.table === "alerts")).toBe(true);
    const text = faults.map((f) => `${f.line} ${f.text}`).join("\n");
    for (const part of ["3 Nobody Clinic is not in the client table", '3 opened is "2026-13-02 06:12"', '3 severity is "Urgent"', '3 minutes is "-4"', '3 outcome is "maybe"', "4 Alert A1 is listed twice"]) {
      expect(text).toContain(part);
    }
  });

  it("refuses a second week, a pick-up before the alert, no rows and missing columns", () => {
    expect(alerts(good, good.replace("A1", "A2").replaceAll("2026-11-02", "2026-11-09")).faults[0].text).toContain("Load one Monday to Sunday week");
    expect(alerts(good.replace("06:20", "06:02")).faults[0].text).toBe("picked_up is before opened.");
    expect(readBook({ ...SAMPLE, alerts: "" }).faults[0].text).toBe("This table is empty.");
    expect(readBook({ ...SAMPLE, alerts: "id,client\n1,2" }).faults[0].text).toContain("Missing: opened, severity");
    expect(readBook({ ...SAMPLE, alerts: HEAD }).faults[0].text).toContain("no rows");
  });

  it("refuses a roster nobody is on and a time zone that does not exist", () => {
    const head = SAMPLE.roster.split("\n")[0];
    expect(readBook({ ...SAMPLE, roster: `${head}\nDay,US,yes,America/New_York,07:00,8,Mon-Fri,0,60` }).faults[0].text).toContain("Nobody is on the roster");
    expect(readBook({ ...SAMPLE, roster: `${head}\nDay,US,yes,Mars/Base,07:00,8,Mon-Fri,1,60` }).faults[0].text).toContain("Mars/Base");
  });

  it("writes the client table back as it was read, names with commas included", () => {
    const { book } = readBook(SAMPLE);
    const clients = book!.clients.map((c, i) => (i === 7 ? c : { ...c, name: `${c.name}, "Inc"` }));
    const again = readBook({ ...SAMPLE, alerts: HEAD + good, clients: writeClients(clients) });
    expect(again.book!.clients).toEqual(clients);
  });

  it("reads days as ranges and lists", () => {
    expect(readDays("Mon-Fri")).toEqual([true, true, true, true, true, false, false]);
    expect(readDays("Sat Sun")).toEqual([false, false, false, false, false, true, true]);
    expect(readDays("Fri-Mon")).toEqual([true, false, false, false, true, true, true]);
    expect(readDays("Funday")).toBeNull();
  });
});
