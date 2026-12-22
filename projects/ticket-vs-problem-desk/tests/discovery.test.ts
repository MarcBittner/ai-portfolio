import { describe, expect, it } from "vitest";
import { OPTIONS, SAMPLE_SESSIONS, memo, rank, recommend, shipGate, startingFigures } from "../src/discovery.js";

describe("discovery", () => {
  it("shows the ticket is a small share of the time lost", () => {
    const ticket = rank(startingFigures()).find((p) => p.id === "status-calls")!;
    expect(ticket.hours).toBe(4);
    expect(ticket.share).toBeLessThan(0.15);
    expect(recommend(startingFigures()).id).toBe("stock-at-order");
  });

  it("follows the figures: with the executive's guess of far more calls, the recommendation moves", () => {
    const figures = startingFigures();
    figures["status-calls"].perWeek = 400;
    expect(recommend(figures).id).toBe("departure-text");
  });

  it("writes a memo that states the ticket, the AI choice and what is given up", () => {
    const text = memo(OPTIONS.find((o) => o.id === "stock-at-order")!, startingFigures());
    expect(text).toContain("You asked for: Add an AI chatbot");
    expect(text).toContain("AI: none.");
    expect(text).toContain("What you give up:");
    expect(text).toContain("status calls stay as they are");
  });

  it("holds the release until five sessions meet the bar", () => {
    expect(shipGate(SAMPLE_SESSIONS).ship).toBe(false);
    expect(shipGate([...SAMPLE_SESSIONS, { tester: "x", correct: true, seconds: 30 }]).ship).toBe(true);
    const failed = shipGate([...SAMPLE_SESSIONS, { tester: "x", correct: false, seconds: 30 }]);
    expect(failed.blockers.join()).toContain("60%");
  });
});
