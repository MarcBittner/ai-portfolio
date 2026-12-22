import { describe, expect, it } from "vitest";
import { fixesFor } from "../src/core/actions.js";
import { MIN_SESSIONS, evaluate, promote, type Release } from "../src/core/gate.js";
import { sampleReleases } from "../src/core/sample.js";

const [ios, android, web] = sampleReleases();
const applyAll = (r: Release) => {
  for (let f = fixesFor(r)[0]; f; f = fixesFor(r)[0]) r = f.apply(r);
  return r;
};

describe("release gate", () => {
  it("starts with one rollout ready, one halted and one held", () => {
    expect([ios, android, web].map((r) => evaluate(r).decision)).toEqual(["promote", "halt", "hold"]);
  });

  it("does not widen a halted rollout", () => {
    expect(promote(android)).toBe(android);
  });

  it("holds a widened rollout until the new stage has enough sessions", () => {
    const wider = promote(ios);
    expect(wider.stage).toBe(25);
    expect(evaluate(wider).decision).toBe("hold");
    expect(evaluate({ ...wider, sessions: MIN_SESSIONS }).decision).toBe("promote");
  });

  it("still holds after the flag is off while a required check is skipped", () => {
    const flagged = fixesFor(android)[0].apply(android);
    expect(evaluate(flagged).decision).toBe("hold");
    expect(evaluate(applyAll(flagged)).decision).toBe("promote");
  });

  it("holds on a pending security patch and clears once it ships", () => {
    expect(evaluate(applyAll(web)).decision).toBe("promote");
  });

  it("holds a release with no tested rollback", () => {
    expect(evaluate({ ...ios, rollbackReady: false }).decision).toBe("hold");
  });
});
