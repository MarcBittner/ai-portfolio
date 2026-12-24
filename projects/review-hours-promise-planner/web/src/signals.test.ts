import { describe, expect, it } from "vitest";
import { sample } from "./sample";
import { signals } from "./signals";

const of = (p = sample()) => signals(p).map((x) => `${x.person}:${x.kind}`);

describe("one-on-one signals", () => {
  it("come out of last week's reviews, worked by hand", () => {
    expect(of()).toEqual(["ines:carries", "tomas:fast-read", "caleb:missing-evidence", "noor:no-reviews"]);
    const [ines, tomas] = signals(sample());
    expect(ines.values).toEqual({ share: 64, reviews: 5, minutes: 370 }); // 370 of 580 minutes
    expect(tomas.values).toEqual({ reviews: 2, lines: 1150, minutes: 45, escaped: 1 });
  });
  it("stay silent on pace with fewer than three reviews", () => {
    const p = sample();
    p.reviews = p.reviews.filter((r) => r.id !== "r8");
    expect(of(p)).not.toContain("tomas:fast-read");
  });
  it("follow the bar: a faster agreed pace clears the signal", () => {
    const p = sample();
    p.bar.medium = 1100;
    expect(of(p)).not.toContain("tomas:fast-read");
  });
  it("say nothing without a review log", () => {
    const p = sample();
    p.reviews = [];
    expect(of(p)).toEqual(["caleb:missing-evidence"]);
  });
  it("always come with another reading and a question", () => {
    for (const x of signals(sample())) {
      expect(x.other).toMatch(/^Could also be/);
      expect(x.ask).toMatch(/\?$/);
    }
  });
});
