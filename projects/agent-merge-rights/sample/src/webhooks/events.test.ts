import { describe, expect, it } from "vitest";
import { batches, type CallEvent, inOrder, isNew, type Subscription, wants } from "./events";

const event = (sequence: number, callId = "a"): CallEvent => ({ name: "call.started", callId, at: 0, sequence });
const all: Subscription = { url: "https://example.test", names: [], paused: false };

describe("webhook events", () => {
  it("go to subscribers of that name, or of everything", () => {
    expect(wants(all, event(1))).toBe(true);
    expect(wants({ ...all, names: ["call.started"] }, event(1))).toBe(true);
    expect(wants({ ...all, names: ["call.ended"] }, event(1))).toBe(false);
    expect(wants({ ...all, paused: true }, event(1))).toBe(false);
  });

  it("are sent in order", () => {
    expect(inOrder([event(3), event(1), event(2)]).map((one) => one.sequence)).toEqual([1, 2, 3]);
  });

  it("are sent ten at a time", () => {
    const events = Array.from({ length: 21 }, (_, index) => event(21 - index));
    expect(batches(events).map((batch) => batch.length)).toEqual([10, 10, 1]);
    expect(batches(events)[0]![0]!.sequence).toBe(1);
    expect(batches([])).toEqual([]);
  });

  it("are taken once", () => {
    const seen = new Map<string, number>();
    expect([event(1), event(1), event(3), event(2), event(1, "b")].map((one) => isNew(seen, one))).toEqual([true, false, true, false, true]);
  });
});
