import { expect, test } from "vitest";
import { type Board, headline, loadShare, streamOf } from "./board";

const board = (summary: Partial<Board["summary"]>) =>
  ({ summary: { onTrack: 0, atRisk: 0, misses: 0, deferred: 0, promisedLate: 0, ...summary }, engineers: [{ id: 1, name: "A", stream: "Web" }], transfers: [{ engineerId: 1, toStream: "Server" }] }) as unknown as Board;

test("a broken promise outranks every other warning", () => {
  expect(headline(board({ promisedLate: 2, misses: 3 }))).toBe("2 customer promises will not be kept on this plan");
  expect(headline(board({ atRisk: 1 }))).toContain("normal pace");
});

test("a stream with work and nobody to do it is overloaded", () => {
  expect(loadShare({ stream: "Web", velocity: 0, slowVelocity: 0, demand: 5, capacity: 0, shortBy: 5, shortAtSprint: 1 })).toBe(Infinity);
});

test("a moved engineer is listed under the new stream", () => {
  expect(streamOf(board({}), 1)).toBe("Server");
});
