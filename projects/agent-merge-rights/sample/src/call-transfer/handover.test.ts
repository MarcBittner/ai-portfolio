import { describe, expect, it } from "vitest";
import { bridgeState, type Fact, freshFacts, speakingTime, whisper } from "./handover";

const NOW = 1_700_000_000_000;
const DAY = 86_400_000;
const fact = (label: string, value: string, heardAt = NOW): Fact => ({ label, value, heardAt });

describe("handing a call over", () => {
  it("keeps four facts, no empty ones and none from yesterday", () => {
    const facts = [fact("a", "1"), fact("b", ""), fact("c", "2", NOW - DAY), fact("d", "3"), fact("e", "4"), fact("f", "5"), fact("g", "6")];
    expect(freshFacts(facts, NOW).map((one) => one.label)).toEqual(["a", "d", "e", "f"]);
  });

  it("estimates the speaking time", () => {
    expect(speakingTime("one two three")).toBe(1_200);
  });

  it("tells the desk why the caller is there", () => {
    expect(whisper("a refund", [fact("Name", "Ada"), fact("Order", "77")], NOW)).toBe("Caller asks about a refund. Name: Ada. Order: 77.");
  });

  it("stops before the whisper gets long", () => {
    const words = (count: number) => Array.from({ length: count }, () => "word").join(" ");
    expect(whisper("a refund", [fact("Note", words(200)), fact("Order", "77")], NOW)).toBe("Caller asks about a refund.");
  });

  it("knows when both sides are there", () => {
    expect(bridgeState({ callerIn: true, deskIn: true, openedAt: NOW - DAY }, NOW)).toBe("joined");
    expect(bridgeState({ callerIn: true, deskIn: false, openedAt: NOW }, NOW)).toBe("joining");
    expect(bridgeState({ callerIn: false, deskIn: true, openedAt: NOW }, NOW)).toBe("joining");
    expect(bridgeState({ callerIn: true, deskIn: false, openedAt: NOW - DAY }, NOW)).toBe("broken");
  });
});
