import { describe, expect, it } from "vitest";
import { createApp, type State } from "../src/app.js";
import { report } from "../src/eval.js";
import { baseOwner, calendar } from "../src/family.js";
import { draft, problem } from "../src/model.js";
import { checkSwap, noteFor } from "../src/plan.js";
import { currentReader } from "../src/reader.js";

const MESSAGE = "You were late on Tuesday the 5th again. Anyway can you have her Friday the 8th? I have a work trip. I can take the 13th instead.";

describe("reader and plan", () => {
  it("follows the alternating week schedule", () => {
    expect(["2027-01-04", "2027-01-06", "2027-01-08", "2027-01-15"].map(baseOwner)).toEqual(["dana", "sam", "dana", "sam"]);
  });

  it("ignores the past complaint and keeps blame out of the note", () => {
    const r = currentReader(MESSAGE, calendar());
    expect(r).toEqual({ give: "2027-01-08", take: "2027-01-13", reason: "work trip" });
    expect(noteFor(r.give, r.take, r.reason)).not.toMatch(/late|again/);
  });

  it("blocks short notice, the birthday, the wrong owner and blame", () => {
    const rules = (give: string, take: string | null, note: string) =>
      checkSwap(calendar(), give, take, note).filter((c) => c.level === "block").map((c) => c.rule);
    expect(rules("2027-01-05", null, "Tue, Jan 5")).toContain("Plan 4.1 notice");
    expect(rules("2027-01-23", null, "Sat, Jan 23")).toContain("Plan 6.2 fixed dates");
    expect(rules("2027-01-13", null, "Wed, Jan 13")).toContain("Night");
    expect(rules("2027-01-08", null, "Fri, Jan 8 as usual")).toContain("Tone");
  });

  it("holds the release bar for the current reader and not the prototype", () => {
    expect(report().current.release).toBe(true);
    expect(report().prototype.release).toBe(false);
  });
});

describe("model answers", () => {
  it("rejects a date the message never mentions", () => {
    expect(problem('{"give":"2027-01-19","take":null}', MESSAGE).why).toMatch(/does not contain/);
  });

  it("falls back to the built-in reader when the model fails", async () => {
    const d = await draft(MESSAGE, calendar(), "", async () => {
      throw new Error("down");
    });
    expect(d.source).toMatch(/Built-in/);
    expect(d.reading.give).toBe("2027-01-08");
  });
});

describe("request flow", () => {
  it("changes the calendar only after the other parent accepts", async () => {
    const app = createApp(async () => {
      throw new Error("down");
    });
    const body = { give: "2027-01-08", take: "2027-01-13", note: noteFor("2027-01-08", "2027-01-13", "") };
    expect((await app("POST", "/api/send", body)).status).toBe(200);
    expect(((await app("GET", "/api/state", {})).body as State).calendar["2027-01-08"]).toBe("dana");
    const after = (await app("POST", "/api/answer", { id: 1, accept: true })).body as State;
    expect([after.calendar["2027-01-08"], after.calendar["2027-01-13"]]).toEqual(["sam", "dana"]);
    expect((await app("POST", "/api/send", body)).status).toBe(422);
  });
});
