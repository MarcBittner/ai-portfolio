import { expect, test } from "vitest";
import type { Call, LadderRow } from "./types";
import { arrow, clock, group, lines, seenBy } from "./view";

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

test("audio that a capture did not record is not drawn as stopped at the firewall", () => {
  const call = { seen: { outside: true, sbc: true }, audio: { in: { outside: { packets: 9, loss: 0, jitter: 0 } }, out: {} } } satisfies Pick<Call, "seen" | "audio">;
  const audio = row("a", { leg: "audio", sbc: false });
  expect(arrow(audio, seenBy(call, audio))).toMatchObject({ stopped: false, known: false });
  expect(arrow(row("b", { sbc: false }), seenBy(call, row("b"))).stopped).toBe(true);
});

test("answers to different requests are not shown as resends", () => {
  const answer = (id: string, cseq: string) => row(id, { label: "200 OK", answer: true, raw: `SIP/2.0 200 OK\r\nCSeq: ${cseq}\r\n` });
  expect(group([answer("a", "1 INVITE"), answer("b", "2 INVITE"), answer("c", "3 BYE")])).toHaveLength(3);
  expect(group([answer("a", "1 INVITE"), answer("b", "1 INVITE"), answer("c", "1 INVITE")])).toHaveLength(1);
});
