import { describe, expect, it } from "vitest";
import { parseText, readFile } from "./read";
import { fixCase, parseName, repairAccents, when } from "./text";

describe("text", () => {
  it("reads names in either order, with titles and suffixes", () => {
    expect(parseName("Hale, Robert")).toEqual({ first: "Robert", last: "Hale" });
    expect(parseName("Dr. Amara Nwosu, PhD")).toEqual({ first: "Amara", last: "Nwosu" });
    expect(parseName("Pieter van der Berg")).toEqual({ first: "Pieter", last: "van der Berg" });
    expect(parseName("Mary Ann Cole Jr.")).toEqual({ first: "Mary Ann", last: "Cole" });
  });
  it("repairs accents only when they are broken", () => {
    expect(repairAccents("MÃ¼ller")).toBe("Müller");
    expect(repairAccents("José")).toBe("José");
    expect(repairAccents("SÃO")).toBe("SÃO");
  });
  it("fixes capitals only when all letters are the same case", () => {
    expect(fixCase("O'NEILL")).toBe("O'Neill");
    expect(fixCase("mcallister")).toBe("McAllister");
    expect(fixCase("VAN DER BERG")).toBe("van der Berg");
    expect(fixCase("DeWitt")).toBe("DeWitt");
  });
  it("reads export dates and Excel dates", () => {
    expect(when("2026-10-03 08:00")).toBe(Date.UTC(2026, 9, 3, 8));
    expect(when("10/3/2026 2:05 PM")).toBe(Date.UTC(2026, 9, 3, 14, 5));
    expect(when("soon")).toBeNull();
    expect(when("13/45/2026")).toBeNull();
  });
});

describe("files", () => {
  it("reads quoted CSV and rows pasted from a sheet", () => {
    expect(parseText('a,"b, c"\n1,"say ""hi"""\n')).toEqual([["a", "b, c"], ["1", 'say "hi"']]);
    expect(parseText("a\tb, c\n1\t2")).toEqual([["a", "b, c"], ["1", "2"]]);
  });
  it("finds the headings under a report title and names what is missing", () => {
    const f = readFile("registration", [["Attendee report"], [], ["First Name", "Last Name", "Registration Status"], ["Una", "Falk", "Accepted"], ["", "", "Accepted"]]);
    expect(f.problem).toBe("");
    expect(f.rows).toHaveLength(1);
    expect(f.rows[0].row).toBe(4);
    expect(f.unreadable).toEqual([5]);
    expect(readFile("registration", [["First Name", "Last Name"], ["Una", "Falk"]]).problem).toContain("Status");
    expect(readFile("registration", []).problem).not.toBe("");
  });
  it("lets a person say which column is which", () => {
    const t = [["First Name", "Last Name", "Is coming"], ["Una", "Falk", "Accepted"]];
    expect(readFile("registration", t, { status: 2 }).problem).toBe("");
  });
});
