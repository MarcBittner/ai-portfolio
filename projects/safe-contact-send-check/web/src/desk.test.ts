import { expect, test } from "vitest";
import { summary, type Desk, type Item } from "./desk";

const desk = (states: Item["state"][], waiting: string | null = null) =>
  ({ waiting, items: states.map((state) => ({ state })) }) as unknown as Desk;

test("an unread message is the only thing the summary talks about", () => {
  expect(summary(desk(["send", "send"], "hi"))).toBe("Nothing goes out while Rio's message is unread.");
});

test("each state is counted in words", () => {
  expect(summary(desk(["send", "send", "stop"]))).toBe("2 can go now, 1 stays here.");
  expect(summary(desk(["hold", "hold", "unknown", "sent"]))).toBe("2 are held, 1 not known, 1 delivered.");
});
