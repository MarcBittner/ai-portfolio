import { describe, expect, test } from "bun:test";
import { baseShift } from "../src/domain.ts";
import { checkModelAnswer, readWithRules } from "../src/note.ts";
import { handle } from "../src/server.ts";

const read = (note: string) =>
  readWithRules(note, baseShift()).changes.map((c) =>
    c.type === "call_out" ? c.nurseId.split("-")[0] : `${c.unit} ${c.type === "census" ? "" : "1:1 "}${c.delta > 0 ? "+" : ""}${c.delta}`).sort();

describe("each change goes to the unit its own words name", () => {
  test.each([
    ["Two discharges from tele, three admits to ICU", ["icu +3", "tele -2"]],
    ["Tele has 2 discharges and ICU has 3 admits", ["icu +3", "tele -2"]],
    ["Two admits to tele from ICU", ["tele +2"]],
    ["2 transfers out to tele from step-down", ["stepdown -2"]],
    ["Two admits coming to ICU from the ED", ["icu +2"]],
    ["ICU has two admits and one discharge", ["icu +2", "icu -1"]],
    ["Ana called out sick for ICU. Two admits.", ["ana", "icu +2"]],
    ["ICU getting 2 more patients", ["icu +2"]],
  ] as [string, string[]][])("%s", (note, expected) => expect(read(note)).toEqual(expected));
});

describe("something that is not happening is not a change", () => {
  test.each([
    ["Bed 3 in ICU is not on a vent", []],
    ["Bed 3 in ICU is no longer on a vent", []],
    ["ICU is not getting 2 admits", []],
    ["Is Ana sick?", []],
    ["Dana and Ana are fine, Ben is sick", ["ben"]],
    ["Ana called out sick. Actually Ana is fine and coming in.", []],
    ["Ana is back, she was sick yesterday", []],
    ["Ana took the sick patient in bed 3", []],
    ["Ana says a patient is sick", []],
    ["ICU patient is off CRRT", []],
  ] as [string, string[]][])("%s", (note, expected) => expect(read(note)).toEqual(expected));
});

describe("the ways people say a nurse is out", () => {
  test.each([
    ["Ana can't make it tonight", ["ana"]],
    ["Ana won't be in tonight", ["ana"]],
    ["Ana is out tonight", ["ana"]],
    ["Ana, Ben and Carla are sick", ["ana", "ben", "carla"]],
    ["Ana just called, she is sick", ["ana"]],
    ["Ana's kid is sick so she can't make it", ["ana"]],
    ["Sam called out. Sam is sick.", ["sam"]],
    ["Rosa is not feeling well and called out", ["rosa"]],
    ["Gus called off", ["gus"]],
    ["Gus called off sick", ["gus"]],
  ] as [string, string[]][])("%s", (note, expected) => expect(read(note)).toEqual(expected));
});

test("a model line saying nothing changed is not shown as a rejected change", () => {
  expect(checkModelAnswer("SICK | Ana\nCENSUS | icu | +0", "Ana called out sick for ICU tonight.", baseShift()))
    .toEqual({ changes: [{ type: "call_out", nurseId: "ana-ruiz" }], rejected: [] });
});

test("the model may know a phrase the rules do not, but not contradict the note", () => {
  expect(checkModelAnswer("SICK | Ana", "Ana has the flu", baseShift()).changes).toHaveLength(1);
  for (const note of ["Is Ana sick?", "Ana and Ben are not sick"])
    expect(checkModelAnswer("SICK | Ana", note, baseShift()).changes).toEqual([]);
});

test("the page and its script are not kept by a cache after a new version ships", async () => {
  for (const path of ["/", "/styles.css"])
    expect((await handle(new Request(`http://x${path}`))).headers.get("cache-control")).toBe("no-cache");
});
