import { describe, expect, it } from "vitest";
import { MAX_STORES, readRoster, readStores, rosterCsv, storesCsv } from "./csv";
import { SAMPLE } from "./sample";

describe("reading the reader's own sheets", () => {
  it("takes back exactly what it hands out", () => {
    expect(readStores(storesCsv(SAMPLE), SAMPLE)).toEqual({ value: SAMPLE, errors: [] });
    expect(readRoster(rosterCsv(SAMPLE), SAMPLE)).toEqual({ value: SAMPLE, errors: [] });
  });

  it("takes nothing when one line is wrong, and says which", () => {
    const bad = "store,day,start,end,people\nHarbor Street,Mon,07:00,15:30,2\nHarbor Street,Mon,07:10,15:30,2\nNowhere,Tue,08:00,12:00,1\nHarbor Street,Fun,08:00,12:00,1\nHarbor Street,Tue,05:00,12:00,1\nHarbor Street,Tue,08:00,12:00,1.5";
    const { value, errors } = readRoster(bad, SAMPLE);
    expect(value).toBeNull();
    expect(errors.map((e) => e.slice(0, 7))).toEqual(["Line 3:", "Line 4:", "Line 5:", "Line 6:", "Line 7:"]);
  });

  it("refuses a shift on a closed day", () => {
    expect(readRoster("store,day,start,end,people\nLinden Arcade,Sun,10:00,14:00,1", SAMPLE).errors[0]).toContain("closed on Sun");
  });

  it("replaces only the stores in the file and adds up repeated lines", () => {
    const { value } = readRoster("Store;x\n".replace(";x", ",Day,Start,End,People") + "\"harbor street\",monday,7:00,15:30,1\nHarbor Street,Mon,07:00,15:30,2\n", SAMPLE);
    expect(value![1].shifts).toEqual([{ day: 0, start: 14, end: 31, people: 3 }]);
    expect(value![0]).toBe(SAMPLE[0]);
  });

  it("refuses empty files, missing columns, wrong numbers, repeats and too many stores", () => {
    expect(readRoster("", SAMPLE).errors[0]).toContain("Nothing to read");
    expect(readRoster("store,day\nA,Mon", SAMPLE).errors[0]).toBe("Missing columns: start, end, people");
    const [head, first] = storesCsv(SAMPLE).split("\n");
    expect(readStores(`${head}\n${first.replace(",980,", ",many,")}`, []).errors[0]).toContain("visitors must be a number");
    expect(readStores(`${head}\n${first}\n${first}`, []).errors[0]).toContain("in the file twice");
    expect(readStores(`${head}\n${first.replace("Canyon", "=Canyon")}`, []).errors[0]).toContain("does not start with");
    const many = Array.from({ length: MAX_STORES + 1 }, (_, i) => first.replace("Canyon Flagship", `S${i}`)).join("\n");
    expect(readStores(`${head}\n${many}`, []).errors[0]).toContain("more than this tool takes");
  });
});
