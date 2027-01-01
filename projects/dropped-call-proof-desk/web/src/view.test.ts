import { expect, test } from "vitest";
import type { LadderRow } from "./types";
import { arrow, clock, group, lines } from "./view";

const row = (id: string, more: Partial<LadderRow> = {}): LadderRow =>
  ({ id, t: 0, at: "", leg: "carrier", in: true, outside: true, sbc: true, label: "INVITE", answer: false, src: "", dst: "", raw: "", ...more });

test("seven refused resends are one line, two different messages stay two", () => {
  const refused = Array.from({ length: 7 }, (_, n) => row(`r${n}`, { sbc: false }));
  const groups = group([row("a"), ...refused, row("b", { label: "BYE" })]);
  expect(groups.map((g) => g.rows.length)).toEqual([1, 7, 1]);
});

test("an arrow stops at the firewall only when both sides were captured", () => {
  const lost = row("a", { sbc: false });
  expect(arrow(lost, { outside: true, sbc: true })).toEqual({ from: 0, to: 1, stopped: true, known: true });
  expect(arrow(lost, { outside: true, sbc: false })).toEqual({ from: 0, to: 1, stopped: false, known: false });
  expect(arrow(row("b", { in: false, outside: false }), { outside: true, sbc: true })).toMatchObject({ from: 2, to: 1, stopped: true });
  expect(arrow(row("c", { leg: "connect", in: false, outside: false }), { outside: true, sbc: true })).toMatchObject({ from: 2, to: 3 });
});

test("times read like a call timer", () => {
  expect(clock(32.04)).toBe("32.0 s");
  expect(clock(932)).toBe("15:32");
});

test("the header that broke the call is marked", () => {
  const found = lines("SIP/2.0 200 OK\r\nContact: <sip:10.20.0.5>\r\nContent-Length: 0\r\n\r\n", "Contact");
  expect(found.filter((l) => l.hit).map((l) => l.text)).toEqual(["Contact: <sip:10.20.0.5>"]);
  expect(lines("v=0\r\nc=IN IP4 10.0.0.1", "c=").map((l) => l.hit)).toEqual([false, true]);
});
