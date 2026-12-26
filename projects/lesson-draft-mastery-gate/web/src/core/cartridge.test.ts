import { unzipSync, zipSync, strFromU8, strToU8 } from "fflate";
import { describe, expect, it } from "vitest";
import { buildCartridge, readBack } from "./cartridge";
import { check, DEFAULTS } from "./check";
import * as fix from "./fixes";
import { parse } from "./parse";
import { SAMPLE } from "./sample";

const svg = strToU8("<svg xmlns='http://www.w3.org/2000/svg'/>");
const files = new Map([["next-word.svg", svg]]);
let ready = fix.addPassage(fix.setKey(fix.trimKeys(SAMPLE), 6, 3), 8);
ready = fix.markRead(ready, parse(ready).lesson.at(-1)!.raw);
ready = fix.removePicture(fix.removeSentence(ready, "A 2023 study found that chatbots make up a source in 47 percent of their answers."), "robot-head.svg");

describe("the course package", () => {
  const report = check(ready, DEFAULTS);
  const zip = buildCartridge(report, files);
  const entries = unzipSync(zip);
  const xml = (name: string) => new DOMParser().parseFromString(strFromU8(entries[name]), "application/xml");

  it("refuses a draft that is held", () => {
    expect(() => buildCartridge(check(SAMPLE, DEFAULTS), files)).toThrow(/held/i);
  });
  it("lists each file in the manifest and holds each file it lists", () => {
    const m = xml("imsmanifest.xml");
    expect(m.querySelector("parsererror")).toBeNull();
    const listed = [...m.getElementsByTagName("file")].map((f) => f.getAttribute("href")).sort();
    expect(listed).toEqual(Object.keys(entries).filter((n) => n !== "imsmanifest.xml").sort());
    const ids = new Set([...m.getElementsByTagName("resource")].map((r) => r.getAttribute("identifier")));
    for (const i of m.getElementsByTagName("item")) if (i.getAttribute("identifierref")) expect(ids.has(i.getAttribute("identifierref"))).toBe(true);
  });
  it("carries the keys, the tries and the feedback", () => {
    const quiz = xml("mastery-check/assessment.xml");
    expect(quiz.querySelector("parsererror")).toBeNull();
    const keys = [...quiz.getElementsByTagName("varequal")].map((v) => v.textContent);
    expect(keys.map((k) => k!.slice(-1)).join("")).toBe("bdacbdcad");
    expect(quiz.documentElement.textContent).toContain("cc_maxattempts2");
    expect(quiz.documentElement.textContent).toContain("Because asking it again can repeat the mistake.");
  });
  it("prints the credit for the picture and escapes what the author typed", () => {
    const page = strFromU8(entries["lesson/lesson.html"]);
    expect(page).toContain("Next-word chart, by Course team");
    expect(page).toContain('src="../media/next-word.svg"');
    const evil = check(ready.replace("Likely is not", "<script>alert(1)</script> [x](javascript:alert) Likely is not"), DEFAULTS);
    const out = strFromU8(unzipSync(buildCartridge(evil, files))["lesson/lesson.html"]);
    expect(out).not.toMatch(/<script|href="javascript/);
  });
  it("reads itself back, and notices a changed key", () => {
    expect(readBack(zip, report)).toEqual({ questions: 9, keys: 9, files: 3, faults: [] });
    const bad = { ...entries, "mastery-check/assessment.xml": strToU8(strFromU8(entries["mastery-check/assessment.xml"]).replace(">q1_b</varequal>", ">q1_c</varequal>")) };
    expect(readBack(zipSync(bad), report).faults).toEqual(["Question 1 has a different key in the package"]);
  });
  it("names pictures it does not hold", () => {
    expect(buildCartridge(report, new Map()).length).toBeGreaterThan(0);
    expect(readBack(buildCartridge(report, new Map()), report).faults).toEqual(["next-word.svg is not in the package. Upload it to the course files."]);
  });
});
