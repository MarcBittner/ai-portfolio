import { describe, expect, it } from "vitest";
import shared from "../../../contract/cases.json";
import { answered, adopt, change, answerQuestion, next, quote, shown, start, type Device } from "./sync";
import type { Answer, BoxState, Edit, View } from "./types";

const state = (lines: BoxState["lines"] = { a: { qty: 1, price: 1000, agreed: 1000, swap: false }, b: { qty: 2, price: 500, agreed: 500, swap: true } }): BoxState => ({
  box: 1, receipts: [], lines, catalog: { a: { name: "A", price: 1000, stock: 9, swap: null }, b: { name: "B", price: 500, stock: 9, swap: "a" } },
});
const view = (seq: number, s = state(), epoch = "e1"): View => ({ epoch, seq, state: s, journal: [], answers: [], last_write_wins: [] });
let n = 0;
const id = () => `op-${++n}`;
const fresh = (): Device => adopt(start("phone"), view(0));
const qty = (d: Device, sku: string) => shown(d)?.lines[sku]?.qty ?? 0;

describe("totals agree with the server, by the shared hand-worked cases", () => {
  for (const c of shared.quotes) it(c.name, () => {
    const s = {
      ...state(Object.fromEntries(Object.entries(c.lines).map(([k, v]) => [k, { qty: (v as number[])[0], agreed: (v as number[])[1], price: (v as number[])[2], swap: false }]))),
      catalog: Object.fromEntries(Object.entries(c.prices).map(([k, price]) => [k, { name: k, price: price as number, stock: 1, swap: null }])),
    };
    expect(quote(s)).toEqual({ goods: c.goods, fee: c.fee, total: c.total, toFree: c.to_free });
  });
});

describe("edits show at once and wait in line", () => {
  it("quick taps on one line become one edit from the first value to the last", () => {
    let d = fresh();
    for (const v of [2, 3, 4]) d = change(d, "a", "qty", v, id());
    expect(qty(d, "a")).toBe(4);
    expect(d.queue).toHaveLength(1);
    expect(d.queue[0]).toMatchObject({ base: 1, value: 4 });
  });
  it("tapping back to where it was sends nothing", () => {
    expect(change(change(fresh(), "a", "qty", 2, id()), "a", "qty", 1, id()).queue).toEqual([]);
  });
  it("an edit that may already be with the server is never rewritten, the next one builds on it", () => {
    let d = next(change(fresh(), "a", "qty", 2, id())).device;
    d = change(d, "a", "qty", 3, id());
    expect(d.queue.map((o) => [o.base, o.value])).toEqual([[1, 2], [2, 3]]);
  });
  it("keeps the price that was on the screen", () => {
    const d = change(fresh(), "a", "qty", 2, id());
    expect(d.queue[0].price_seen).toBe(1000);
  });
});

describe("answers", () => {
  const send = (d: Device, a: Answer, v: View) => { const s = next(d); return answered(s.device, s.op!.op_id, a, v); };
  it("a lost reply leaves the edit first in line under the same id", () => {
    const d = change(fresh(), "a", "qty", 2, id());
    const first = next(d), again = next(first.device);
    expect(again.op).toEqual(first.op);
  });
  it("a conflict shows the other device's value and asks, and drops edits built on the lost one", () => {
    let d = next(change(fresh(), "a", "qty", 2, id())).device;
    d = change(change(d, "a", "qty", 3, id()), "b", "qty", 1, id());
    const theirs = state({ b: { qty: 2, price: 500, agreed: 500, swap: true } });
    d = send(d, { kind: "conflict", theirs: 0 }, view(1, theirs));
    expect(qty(d, "a")).toBe(0);
    expect(qty(d, "b")).toBe(1);
    expect(d.questions).toMatchObject([{ sku: "a", kind: "conflict", mine: 3, theirs: 0 }]);
    expect(d.queue.map((o) => o.sku)).toEqual(["b"]);
  });
  it("keeping mine is a new edit on top of the value I was shown; leaving it sends nothing", () => {
    let d = change(fresh(), "a", "qty", 2, id());
    const first = d.queue[0].op_id;
    d = send(d, { kind: "conflict", theirs: 0 }, view(1, state({})));
    const yes = answerQuestion(d, first, true, id()), no = answerQuestion(d, first, false, id());
    expect(yes.queue[0]).toMatchObject({ base: 0, value: 2, answers: first });
    expect(yes.questions).toEqual([]);
    expect(no.queue).toEqual([]);
    expect(no.questions).toEqual([]);
  });
  it("a late edit is offered to the next box", () => {
    let d = change(fresh(), "a", "qty", 2, id());
    const first = d.queue[0].op_id;
    d = send(d, { kind: "late" }, view(1, { ...state(), box: 2 }));
    expect(d.questions[0]).toMatchObject({ kind: "late", box: 1 });
    expect(answerQuestion(d, first, true, id()).queue[0]).toMatchObject({ box: 2, base: 1, value: 2 });
  });
  it("a late question still names the box it missed after one more box has left", () => {
    let d = change(fresh(), "a", "qty", 2, id());
    d = send(d, { kind: "late" }, view(2, { ...state(), box: 3 }));
    expect(d.questions[0].box).toBe(1);
  });
  it("a second edit that was already waiting for the packed box asks as one question", () => {
    let d = next(change(fresh(), "a", "qty", 2, id())).device;
    d = change(d, "a", "qty", 3, id());
    d = send(d, { kind: "late" }, view(1, { ...state(), box: 2 }));
    expect(d.questions).toMatchObject([{ kind: "late", mine: 3 }]);
    expect(d.queue).toEqual([]);
  });
  it("touching the line again answers its question", () => {
    let d = change(fresh(), "a", "qty", 2, id());
    d = send(d, { kind: "conflict", theirs: 5 }, view(1, state({ a: { qty: 5, price: 1000, agreed: 1000, swap: false } })));
    d = change(d, "a", "qty", 4, id());
    expect(d.questions).toEqual([]);
    expect(d.queue[0]).toMatchObject({ base: 5, value: 4 });
  });
});

describe("what a device believes", () => {
  it("an older view does not replace a newer one, a rebuilt box does", () => {
    const d = adopt(adopt(fresh(), view(5)), view(3));
    expect(d.view!.seq).toBe(5);
    expect(adopt(d, view(1, state(), "e2")).view!.seq).toBe(1);
  });
});

// A small server with the same edit rules, to run many random evenings.
function server() {
  const s = state(), seen = new Map<string, Answer>(), writes: string[] = [];
  let seq = 0;
  return { s, writes, view: () => view(seq, structuredClone(s)), post(op: Edit): Answer {
    const old = seen.get(op.op_id);
    if (old) return old;
    const now = s.lines[op.sku]?.qty ?? 0;
    const a: Answer = now !== op.value && now !== op.base ? { kind: "conflict", theirs: now } : { kind: "applied" };
    if (a.kind === "applied" && now !== op.value) {
      writes.push(op.op_id);
      if (op.value === 0) delete s.lines[op.sku]; else s.lines[op.sku] = { qty: op.value as number, price: 1000, agreed: 1000, swap: false };
    }
    seen.set(op.op_id, a); seq++;
    return a;
  } };
}
it("300 random evenings with lost requests and replies end with both devices and the server agreeing", () => {
  let seed = 11;
  const rnd = (k: number) => (seed = (seed * 48271) % 2147483647) % k;
  for (let run = 0; run < 300; run++) {
    const srv = server();
    const ds: Device[] = [adopt(start("phone"), srv.view()), adopt(start("laptop"), srv.view())];
    const step = (i: number, chaos: boolean) => {
      const { device, op } = next(ds[i]);
      ds[i] = device;
      if (!op) { ds[i] = adopt(ds[i], srv.view()); return; }
      const luck = chaos ? rnd(4) : 3;
      if (luck === 0) return;
      const a = srv.post(op), v = srv.view();
      if (luck === 1) return;
      ds[i] = answered(ds[i], op.op_id, a, v);
    };
    for (let k = 0; k < 40; k++) {
      const i = rnd(2);
      if (rnd(3) === 0) ds[i] = change(ds[i], rnd(2) ? "a" : "b", "qty", rnd(5), id()); else step(i, true);
    }
    for (let guard = 0; guard < 200 && ds.some((d) => d.queue.length || d.questions.length); guard++)
      for (const i of [0, 1]) {
        if (ds[i].questions[0]) ds[i] = answerQuestion(ds[i], ds[i].questions[0].op_id, rnd(2) === 0, id());
        step(i, false);
      }
    for (const i of [0, 1]) { step(i, false); expect(shown(ds[i])!.lines).toEqual(srv.s.lines); }
    expect(new Set(srv.writes).size).toBe(srv.writes.length);
  }
});
