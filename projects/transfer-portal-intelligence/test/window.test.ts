import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { WINDOWS, startedIn2022, transferFact } from "../lib/law";

const ROOT = join(__dirname, "..");
const files = (dir: string): string[] => readdirSync(join(ROOT, dir), { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(`${dir}/${e.name}`) : [`${dir}/${e.name}`]));
const TEXTS = [...["app", "components", "lib", "supabase"].flatMap(files), "data/build_football.py", "data/build_basketball.py", "README.md"].filter((f) => /\.(tsx?|sql|py|md)$/.test(f));
const read = (f: string) => readFileSync(join(ROOT, f), "utf8");
const long = (iso: string) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "UTC" });

describe("the football window", () => {
  it("has one end date, and its words agree with it", () => {
    expect(TEXTS.filter((f) => read(f).includes(WINDOWS.football.close))).toEqual(["lib/law.ts"]);
    expect(WINDOWS.football.text).toBe(`${long(WINDOWS.football.open)} to ${long(WINDOWS.football.close)}, 2027`);
    expect(read("data/build_football.py")).toContain(`WINDOW = "${WINDOWS.football.text}"`);
  });
  it("is nowhere written with the old dates", () => {
    const old = /Jan(uary|\.)? 4 (to|through|-) ?(Jan(uary|\.)? )?13\b|Jan(uary|\.)? 1[35]\b(?!,? 20(1|2[0-6]))|2027-01-1[35]|ten-day window|10-day window/;
    expect(TEXTS.filter((f) => old.test(read(f)))).toEqual([]);
  });
});

describe("a move in 2026-27", () => {
  it("uses the free transfer, under either position of the switch", () => {
    expect(transferFact(1, "signed", "JR", true)).toMatchObject({ value: "Used by this move", tone: "warn" });
    expect(transferFact(1, "signed", "GR", true).note).toMatch(/graduate degree/);
    expect(transferFact(1, "unsigned", "JR", true).note).toMatch(/this move uses his one free transfer/);
    expect(transferFact(0, "unsigned").note).toMatch(/a move made in 2026-27 uses it/);
  });
  it("knows who began in 2022 and has a window of his own", () => {
    expect(startedIn2022(["2025", "2023", "2022"])).toBe(true);
    expect(startedIn2022(["2022-23"])).toBe(true);
    expect(startedIn2022(["2022", "2021"])).toBe(false);
    expect(startedIn2022(["2024", "2023"])).toBe(false);
  });
});
