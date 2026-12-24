import { describe, expect, it } from "vitest";
import { chooseDesk, type Desk, freeSlots, hasRoom, isRested, load } from "./targets";

const NOW = 1_700_000_000_000;

function desk(name: string, over: Partial<Desk> = {}): Desk {
  return { name, number: "+441632960001", skills: ["billing"], openCalls: 1, capacity: 4, lastCallEndedAt: 0, ...over };
}

describe("choosing a desk", () => {
  it("has room below its capacity only", () => {
    expect(hasRoom(desk("a", { openCalls: 3 }))).toBe(true);
    expect(hasRoom(desk("a", { openCalls: 4 }))).toBe(false);
  });

  it("gives a desk a pause after a call", () => {
    expect(isRested(desk("a", { lastCallEndedAt: NOW }), NOW)).toBe(false);
    expect(isRested(desk("a"), NOW)).toBe(true);
  });

  it("measures how full a desk is", () => {
    expect(load(desk("a", { openCalls: 1, capacity: 4 }))).toBe(0.25);
    expect(load(desk("a", { openCalls: 0, capacity: 0 }))).toBe(1);
  });

  it("takes the least busy desk with the skill", () => {
    const desks = [
      desk("busy", { openCalls: 3 }),
      desk("quiet", { openCalls: 1 }),
      desk("also quiet", { openCalls: 1 }),
      desk("wrong skill", { openCalls: 0, skills: ["sales"] }),
      desk("full", { openCalls: 0, capacity: 0 }),
      desk("just finished", { openCalls: 0, lastCallEndedAt: NOW }),
    ];
    expect(chooseDesk(desks, "billing", NOW)?.name).toBe("quiet");
    expect(chooseDesk(desks, "returns", NOW)).toBeNull();
  });

  it("adds up the free places for a skill", () => {
    expect(freeSlots([desk("a"), desk("b", { openCalls: 2 }), desk("c", { skills: ["sales"] })], "billing")).toBe(5);
  });
});
