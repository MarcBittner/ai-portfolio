import { describe, expect, it } from "vitest";
import { ApiError, type Night, type Option } from "./api";
import { customerMessage, headline, late, NightStore, readVan, why } from "./store";

function disk(start: string | null = null) {
  let v = start;
  return { getItem: () => v, setItem: (_: string, x: string) => { v = x; }, read: () => JSON.parse(v ?? "null") };
}

describe("a server that forgot the night", () => {
  it("gets a new night and the same actions, then the new action once", async () => {
    let made = 0;
    const calls: string[] = [];
    const alive = new Set<string>();
    const send = async (path: string) => {
      const m = path.match(/nights\/(\w+)(?:\/(\w+))?/);
      if (!m) { const id = `n${++made}`; alive.add(id); return { id } as Night; }
      if (!alive.has(m[1])) throw new ApiError("This night is no longer on the server.", 404);
      if (m[2]) calls.push(`${m[1]}:${m[2]}`);
      if (m[2] === "dispatch" && calls.filter((c) => c.endsWith("dispatch")).length > 1) throw new ApiError("refused", 409);
      return { id: m[1] } as Night;
    };
    const d = disk();
    const s = new NightStore(send, d);
    await s.open();
    await s.act("partner"); await s.act("dispatch");
    alive.clear();
    const n = await s.act("options");
    expect(n.id).toBe("n2");
    expect(calls).toEqual(["n1:partner", "n1:dispatch", "n2:partner", "n2:dispatch", "n2:options"]);
    expect(d.read()).toMatchObject({ id: "n2", actions: [{ what: "partner" }, { what: "dispatch" }, { what: "options" }] });
  });

  it("does not keep an action the server refused", async () => {
    const d = disk('{"id":"a","actions":[]}');
    const s = new NightStore(async () => { throw new ApiError("no", 409); }, d);
    await expect(s.act("dispatch")).rejects.toThrow("no");
    expect(d.read().actions).toEqual([]);
  });

  it("starts fresh when the kept data is broken", async () => {
    const s = new NightStore(async () => ({ id: "x" }) as Night, disk("{oops"));
    expect((await s.open()).id).toBe("x");
  });
});

const night = {
  partners: [{ name: "North", promised: "16:30", ready: "18:40", late: true }, { name: "Harbor", late: false }],
  orders: [{ code: "1", late: true, evening: "tonight", from: "18:00", to: "19:00", moved_by: "", delivered_at: null, bags: [{ what: "Coat", late: true, place: "partner" }] }, { code: "2", late: false }],
  steps: [{ order: "1", clock: "18:20", part: true }],
} as unknown as Night;

it("puts the problem in one sentence", () => {
  expect(late("16:30", "18:40")).toBe("2 h 10 min");
  expect(headline(night)).toBe("North is 2 h 10 min late. 1 of tonight's 2 orders wait for its bags.");
});

it("tells the customer what comes tonight and what follows", () => {
  expect(customerMessage(night, "1")).toBe("We come tonight at about 18:20. Still at the cleaner: coat. That follows tomorrow.");
});

it("does not blame the cleaner when an on-time customer is moved", () => {
  const moved = (isLate: boolean) => ({ ...night, orders: [{ code: "1", late: isLate, evening: "tomorrow", moved_by: "dispatch", from: "18:00", to: "19:00", delivered_at: null, bags: [] }] }) as unknown as Night;
  expect(customerMessage(moved(false), "1")).toBe("Sorry. Our vans run late tonight and cannot reach you by 19:00. We come tomorrow between 18:00 and 19:00.");
  expect(customerMessage(moved(true), "1")).toContain("not all back from the cleaner in time");
});

it("says that a van drives back only when one does", () => {
  const o = (loads: number[]) => ({ key: "return", moved: ["9"], partial: [], complete: true, vans: { V: loads.map((at) => ({ kind: "load", at })) } }) as unknown as Option;
  const all = [o([1050]), o([1050])];
  expect(why(o([1050, 1125]), all, 1050)).toContain("drives back once");
  expect(why(o([1050]), all, 1050)).toContain("No van can fetch the late bags");
});

it("keeps the scans of a van without signal through a reload, and ignores broken ones", () => {
  const off = { van: "V", steps: [], queue: [{ id: "a", position: 0, at: 1050 }] };
  expect(readVan({ getItem: () => JSON.stringify(off) })).toEqual(off);
  expect(readVan({ getItem: () => "{oops" })).toBeNull();
  expect(readVan({ getItem: () => '{"van":1}' })).toBeNull();
});
