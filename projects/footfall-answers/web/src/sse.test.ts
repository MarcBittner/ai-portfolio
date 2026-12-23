import { expect, test } from "vitest";
import { parseEvents } from "./sse";

test("keeps a half-received event for the next chunk", () => {
  const { events, rest } = parseEvents('data: {"a":1}\n\ndata: {"b"');
  expect(events).toEqual([{ a: 1 }]);
  expect(rest).toBe('data: {"b"');
});
