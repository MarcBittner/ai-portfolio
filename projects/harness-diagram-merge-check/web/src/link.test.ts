import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { overlay, SeatLink, type Socket } from "./link";
import type { Edit, RoomState } from "./types";

class Fake implements Socket {
  sent: any[] = [];
  onmessage: Socket["onmessage"] = null;
  onclose: Socket["onclose"] = null;
  send(d: string) { this.sent.push(JSON.parse(d)); }
  close() { this.onclose?.({ code: 1000, reason: "" }); }
  say(m: object) { this.onmessage?.({ data: JSON.stringify(m) }); }
}

const doc = { nodes: {}, wires: { W3: { id: "W3", label: "W3", a: "PD1", b: "J1", awg: 14, length: 6, fuse: 10, bundle: null } }, next: 4 };
const state = (rev: number, epoch = "e1") => ({ type: "state", epoch, rev, doc }) as unknown as RoomState;
const thin: Edit = { kind: "set", target: "wire", key: "W3", field: "awg", value: 18 };

let sockets: Fake[];
let link: SeatLink;
beforeEach(() => {
  vi.useFakeTimers();
  sockets = [];
  link = new SeatLink("harness", "c1", () => { sockets.push(new Fake()); return sockets.at(-1)!; }, () => {});
  link.connect();
  sockets[0].say(state(1));
});
afterEach(() => { vi.useRealTimers(); });

test("an offline edit shows at once, waits, and is sent with the revision it was made on", () => {
  link.goOffline();
  link.edit(thin);
  expect(overlay(link.state!.doc, link.pending).wires.W3.awg).toBe(18);
  expect(sockets[0].sent).toEqual([]);
  link.connect();
  expect(sockets[1].sent).toEqual([]);
  sockets[1].say(state(4));
  expect(sockets[1].sent[0].ops).toMatchObject([{ key: "W3", value: 18, base: 1 }]);
});

test("a dropped line reconnects by itself and resends the unanswered edit under the same id", () => {
  link.edit(thin);
  const first = sockets[0].sent[0].ops[0].id;
  sockets[0].close();
  expect(link.status).toBe("lost");
  vi.advanceTimersByTime(600);
  sockets[1].say(state(2));
  expect(sockets[1].sent[0].ops[0].id).toBe(first);
  sockets[1].say({ type: "ack", results: { [first]: "applied" } });
  expect(link.pending).toEqual([]);
});

test("going offline on purpose does not reconnect", () => {
  link.goOffline();
  vi.advanceTimersByTime(60000);
  expect(sockets).toHaveLength(1);
});

test("edits waiting for a drawing that was reset are dropped and the reader is told", () => {
  link.goOffline();
  link.edit(thin);
  link.connect();
  sockets[1].say(state(1, "e2"));
  expect(link.pending).toEqual([]);
  expect(sockets[1].sent).toEqual([]);
  expect(link.notice).toContain("not applied: 1.");
});

test("a refused edit leaves the screen and says why", () => {
  link.edit(thin);
  sockets[0].say({ type: "ack", results: { [link.pending[0].id]: "refused: Gauge must be one of 22, 20" } });
  expect(overlay(link.state!.doc, link.pending).wires.W3.awg).toBe(14);
  expect(link.notice).toContain("Gauge must be");
});
