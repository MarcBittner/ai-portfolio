import { describe, expect, it } from "vitest";
import { ApiError, type Night } from "./api";
import { customerMessage, headline, late, NightStore } from "./store";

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
