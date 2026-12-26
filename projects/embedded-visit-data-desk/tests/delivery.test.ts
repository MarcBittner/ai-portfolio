import { describe, expect, it } from "vitest";
import { nextMessage, situation, type Attempt, type Outcome } from "@/lib/delivery";

const full = { "program.action": "pause", nudge: true };
const at = (seq: number, number: number, data: object, outcome: Outcome): Attempt => ({ seq, number, messageId: `m${number}`, data: data as Attempt["data"], outcome });
const look = (desired: object, attempts: Attempt[], receiver: "number" | "repeat" = "number", check: { seq: number; number: number; data: object } | null = null) =>
  situation({ desired: desired as Attempt["data"], attempts, receiver, check: check as never });

describe("what the client may hold", () => {
  it("starts with an update due, or nothing at all", () => {
    expect(look(full, []).state).toBe("due");
    expect(look({}, []).state).toBe("nothing");
  });
  it("a timeout may have arrived, a refusal did not", () => {
    expect(look({}, [at(1, 1, full, "unknown")])).toMatchObject({ state: "correction", wrong: ["nudge", "program.action"] });
    expect(look({}, [at(1, 1, full, "refused")]).state).toBe("nothing");
  });
  it("counts a request that is still on its way", () => {
    expect(look({}, [at(1, 1, full, "started")]).state).toBe("correction");
  });
  it("an answered correction closes an older timeout when the receiver compares numbers", () => {
    const log = [at(1, 1, full, "unknown"), at(2, 2, {}, "delivered")];
    expect(look({}, log, "number").state).toBe("in_step");
    expect(look({}, log, "repeat")).toMatchObject({ state: "open_risk", wrong: ["nudge", "program.action"] });
  });
  it("an answered retry of the same message settles its own timeout", () => {
    const log = [at(1, 1, full, "unknown"), at(2, 1, full, "delivered")];
    expect(look(full, log, "repeat").state).toBe("in_step");
  });
  it("a check that finds old data asks for another correction, and that one closes it", () => {
    const log = [at(1, 1, full, "delivered"), at(2, 2, {}, "delivered")];
    const check = { seq: 2, number: 1, data: full };
    expect(look({}, log, "repeat", check).state).toBe("correction");
    expect(look({}, [...log, at(3, 3, {}, "delivered")], "repeat", check).state).toBe("in_step");
  });
  it("a check that finds nothing does not settle a request that can still arrive", () => {
    expect(look({}, [at(1, 1, full, "unknown")], "number", { seq: 1, number: 0, data: {} }).state).toBe("correction");
  });
  it("a narrower permission leaves only the extra fields wrong", () => {
    expect(look({ nudge: true }, [at(1, 1, full, "delivered")])).toMatchObject({ state: "correction", wrong: ["program.action"] });
  });
  it("a changed value is an update, not a correction", () => {
    expect(look({ ...full, "program.action": "continue" }, [at(1, 1, full, "delivered")]).state).toBe("due");
  });
});

describe("the next message", () => {
  it("repeats the same number only for the same contents", () => {
    const log = [at(1, 1, full, "unknown")];
    expect(nextMessage(full, log)).toEqual({ repeat: true, number: 1, messageId: "m1" });
    expect(nextMessage({}, log)).toEqual({ repeat: false, number: 2 });
  });
  it("takes a new number after an answered one", () => {
    expect(nextMessage({}, [at(1, 1, full, "unknown"), at(2, 2, {}, "delivered")])).toEqual({ repeat: false, number: 3 });
  });
});
