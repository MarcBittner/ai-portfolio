import { beforeAll, describe, expect, it } from "vitest";
import { check, compare, type Result } from "./check";
import { REPAIRS, repair } from "./repairs";
import { parseCarts } from "./carts";
import { groups } from "./groups";
import { price, toCents } from "./price";
import { functionInput } from "./input";
import { runAll, validate } from "./runner";
import { CODES, DRAFT, sampleCarts, SETTINGS } from "./sample";
import type { Answer, Cart, Settings } from "./types";

const carts = sampleCarts();
const kibble = "Adult chicken kibble, 12 lb";
const find = (test: (c: Cart) => boolean) => carts.find(test)!;
const isSub = (c: Cart) => c.lines.some((l) => l.sellingPlanAllocation);
const tripled = find((c) => c.code === "WELCOME20" && isSub(c) && c.lines[0].merchandise.title === kibble);
const percent = (ids: string[], value: number): Answer => ({ ok: true, operations: [{ productDiscountsAdd: { selectionStrategy: "ALL", candidates: [{ targets: ids.map((id) => ({ cartLine: { id } })), value: { percentage: { value } } }] } }] });
const none: Answer = { ok: true, operations: [] };

describe("what a cart pays", () => {
  it("stacks subscription price, product discount and order code in that order", () => {
    // List 3 x 64 = 192. Subscription 30% off: 134.40. 25% off: 100.80. 20% off the rest: 80.64.
    const p = price(tripled, percent([tripled.lines[0].id], 25), CODES, SETTINGS);
    expect([p.list, p.before, p.paid]).toEqual([19200, 13440, 8064]);
    // Bags 66, order 5, three bags to ship 15, card 2.9% of 80.64 + 0.30 = 2.64. 80.64 - 88.64 = -8.00
    expect(p.contribution).toBe(-800);
    expect(p.steps.map((s) => s.amount)).toEqual([-5760, -3360, -2016]);
  });
  it("gives the better one when the two may not combine", () => {
    const apart: Settings = { ...SETTINGS, combinesWith: { productDiscounts: true, orderDiscounts: false } };
    // 25% of 134.40 is 33.60, the code is worth 26.88.
    const p = price(tripled, percent([tripled.lines[0].id], 25), CODES, apart);
    expect(p.paid).toBe(10080);
    expect(p.applied).toEqual(["launch"]);
    expect(price(tripled, percent([tripled.lines[0].id], 10), CODES, apart).applied).toEqual(["WELCOME20"]);
  });
  it("needs both sides to agree before it combines", () => {
    const codes = CODES.map((c) => ({ ...c, combinesWith: { productDiscounts: false, orderDiscounts: false } }));
    expect(price(tripled, percent([tripled.lines[0].id], 25), codes, SETTINGS).applied).toEqual(["launch"]);
  });
  it("applies one product discount to a line, the larger one", () => {
    const chews = find((c) => c.code === "CHEWS5");
    const line = chews.lines.find((l) => l.merchandise.title === "Dental chews")!;
    expect(price(chews, percent([line.id], 10), CODES, SETTINGS).paid).toBe(price(chews, none, CODES, SETTINGS).paid);
    expect(price(chews, percent([line.id], 50), CODES, SETTINGS).paid).toBeLessThan(price(chews, none, CODES, SETTINGS).paid);
  });
  it("limits a target to the quantity it names and never pays money out", () => {
    const l = tripled.lines[0];
    const one: Answer = { ok: true, operations: [{ productDiscountsAdd: { selectionStrategy: "FIRST", candidates: [{ targets: [{ cartLine: { id: l.id, quantity: 1 } }], value: { fixedAmount: { amount: 999 } } }] } }] };
    expect(price({ ...tripled, code: null }, one, CODES, SETTINGS).paid).toBe(13440 - 4480);
  });
  it("reads money as cents without drifting", () => {
    expect([toCents("0.29"), toCents("64"), toCents("1.005"), toCents(1e-7)]).toEqual([29, 6400, 101, 0]);
  });
});

describe("the function, run for real", () => {
  it("does not hand the store's costs to the function", () => {
    expect(JSON.stringify(functionInput(tripled, SETTINGS))).not.toContain("unitCost");
  });
  it("reports a crash, an endless loop, a missing export and a wrong shape instead of failing", async () => {
    const run = async (code: string) => (await runAll(code, [tripled], SETTINGS))[0];
    const wrap = (body: string) => `export function cartLinesDiscountsGenerateRun(input) { ${body} }`;
    expect(await run(wrap("return input.cart.nothing.here;"))).toMatchObject({ ok: false, error: expect.stringContaining("TypeError") });
    expect(await run(wrap("while (true) {}"))).toMatchObject({ ok: false, error: expect.stringContaining("too long") });
    expect(await run("const x = 1;")).toMatchObject({ ok: false, error: expect.stringContaining("cartLinesDiscountsGenerateRun") });
    expect(await run("export function (")).toMatchObject({ ok: false, error: expect.stringContaining("SyntaxError") });
    expect(await run(wrap("return { operations: [{ productDiscountsAdd: { candidates: [], selectionStrategy: 'BEST' } }] };"))).toMatchObject({ ok: false, error: expect.stringContaining("selectionStrategy") });
    expect(await run(wrap("const a = []; while (true) a.push(new Array(100000).fill(1));"))).toMatchObject({ ok: false });
    expect(await run(wrap("return { operations: [] };"))).toEqual(none);
  }, 30_000);
  it("says on which line a crash is", async () => {
    const donation = find((c) => c.lines.some((l) => l.merchandise.title === "Shelter donation"));
    const line = DRAFT.split("\n").findIndex((l) => l.includes("hasAnyTag")) + 1;
    expect((await runAll(DRAFT, [donation], SETTINGS))[0]).toMatchObject({ ok: false, error: expect.stringContaining(`(line ${line})`) });
  });
  it("gives up after three carts that never end", async () => {
    const start = performance.now();
    const r = await runAll("export function cartLinesDiscountsGenerateRun() { while (true) {} }", carts, SETTINGS);
    expect(r.every((a) => !a.ok)).toBe(true);
    expect(performance.now() - start).toBeLessThan(5000);
  }, 30_000);
  it("starts every cart from a clean slate", async () => {
    const code = "let seen = 0; export function cartLinesDiscountsGenerateRun() { seen++; if (seen > 1) throw new Error('kept state'); return { operations: [] }; }";
    expect(await runAll(code, [tripled, tripled], SETTINGS)).toEqual([none, none]);
  });
  it("refuses a discount on a line that is not in the cart, or above 100 percent", () => {
    const op = (id: string, value: number) => ({ operations: [{ productDiscountsAdd: { selectionStrategy: "ALL", candidates: [{ targets: [{ cartLine: { id } }], value: { percentage: { value } } }] } }] });
    expect(validate(op("gid://nope", 10), tripled)).toMatchObject({ ok: false });
    expect(validate(op(tripled.lines[0].id, 101), tripled)).toMatchObject({ ok: false });
    expect(validate(op(tripled.lines[0].id, 100), tripled)).toMatchObject({ ok: true });
    expect(validate(null, tripled)).toMatchObject({ ok: false });
  });
});

describe("the launch check on the sample", () => {
  let draft: Result;
  beforeAll(async () => {
    draft = check(carts, await runAll(DRAFT, carts, SETTINGS), CODES, SETTINGS);
  });
  const after = async (ids: string[], s: Settings = SETTINGS) => {
    const code = ids.reduce((c, id) => repair(c, REPAIRS.find((r) => r.id === id)!)!, DRAFT);
    return check(carts, await runAll(code, carts, s), CODES, s);
  };
  it("finds the counts laid out in sample.ts", () => {
    expect(carts).toHaveLength(600);
    // 36 + 22 subscription first orders of three bags with WELCOME20.
    expect(draft.below).toHaveLength(58);
    // 27 with a donation line crash the function, 30 mix two kinds of bag.
    expect(draft.missed).toHaveLength(57);
    expect(draft.missed.filter((m) => m.error)).toHaveLength(27);
    expect(draft.ready).toBe(false);
    // 58 + 40 + 60 + 45 + 27 + 30 carts hold three bags.
    expect(draft.qualify).toBe(260);
  });
  it("loses nothing on carts that lost money before the launch", () => {
    expect(draft.belowToday).toBe(0);
  });
  it("each code repair clears its own fault and no other", async () => {
    expect((await after(["custom-product"])).missed).toHaveLength(30);
    expect((await after(["count-across"])).missed).toHaveLength(27);
    expect((await after(["custom-product", "count-across"])).missed).toHaveLength(0);
  });
  it("is ready once the code is repaired and the launch no longer combines with order codes", async () => {
    const r = await after(["custom-product", "count-across"], { ...SETTINGS, combinesWith: { productDiscounts: true, orderDiscounts: false } });
    expect(r.below).toHaveLength(0);
    expect(r.missed).toHaveLength(0);
    expect([r.today, r.launch, r.today - r.launch]).toEqual([2623519, 1879293, 744226]);
    expect(r.ready).toBe(true);
  });
  it("leaving subscribers out without changing the advert breaks the promise to them", async () => {
    const ids = ["custom-product", "count-across", "subscriptions"];
    const out = { ...SETTINGS, includeSubscriptions: false };
    const quiet = await after(ids, out);
    expect(quiet.ready).toBe(true);
    // The same code told to skip subscribers, while the advert still speaks to everybody: 36 + 22 + 40 carts.
    const code = ids.reduce((c, id) => repair(c, REPAIRS.find((r) => r.id === id)!)!, DRAFT);
    const loud = check(carts, await runAll(code, carts, out), CODES, SETTINGS);
    expect(loud.missed).toHaveLength(98);
  });
  it("names the growth in orders that pays for the discount", () => {
    expect(draft.growth).toBeCloseTo(draft.today / draft.launch - 1, 10);
    expect(draft.today).toBeGreaterThan(draft.launch);
  });
  it("compares the options by running the code for each", async () => {
    const rows = await compare(DRAFT, carts, CODES, SETTINGS);
    expect(rows).toHaveLength(12);
    const same = rows.find((r) => r.settings.percentage === 25 && r.settings.combinesWith.orderDiscounts && r.settings.includeSubscriptions)!;
    expect(same.below).toBe(58);
    expect(rows.every((r) => !r.ready)).toBe(true);
    // The draft ignores the subscriber setting, so switching it changes nothing it gives away.
    const off = rows.find((r) => r.settings.percentage === 25 && r.settings.combinesWith.orderDiscounts && !r.settings.includeSubscriptions)!;
    expect(off.launch).toBe(same.launch);
  }, 60_000);
});

describe("what the advert says against what the code gives", () => {
  const apart: Settings = { ...SETTINGS, combinesWith: { productDiscounts: true, orderDiscounts: false } };
  const fix = (ids: string[]) => ids.reduce((c, id) => repair(c, REPAIRS.find((r) => r.id === id)!)!, DRAFT);
  it("is not ready while the code still pays subscribers the advert leaves out", async () => {
    const s = { ...apart, includeSubscriptions: false };
    const r = check(carts, await runAll(fix(["custom-product", "count-across"]), carts, s), CODES, s);
    // 36 + 22 + 40 subscription carts of three bags.
    expect(r.extra).toHaveLength(98);
    expect(r.ready).toBe(false);
    expect(groups(r, CODES, s).filter((g) => g.fault === "extra").reduce((n, g) => n + g.count, 0)).toBe(98);
  });
  it("is not ready when the code gives the offer to a cart with one bag", async () => {
    const s = apart;
    const r = check(carts, await runAll(fix(["custom-product", "count-across"]).replace("count >= minQuantity", "count >= 1"), carts, s), CODES, s);
    // 90 + 50 + 40 + 35 + 25 carts hold one or two bags.
    expect(r.extra).toHaveLength(240);
    expect(r.ready).toBe(false);
  });
  it("does not let another code hide a missed offer", () => {
    const s = { ...SETTINGS, percentage: 15 };
    const r = check([tripled], [none], CODES, s);
    // 134.40 less 15% is 114.24, less 20% is 91.39. The code alone leaves 107.52.
    expect(r.missed).toHaveLength(1);
    expect([r.missed[0].promised, r.missed[0].got]).toEqual([4301, 2688]);
  });
  it("lists a cart that breaks the function even when the offer is not for it", () => {
    const chews = find((c) => c.code === "CHEWS5");
    const r = check([chews], [{ ok: false, error: "TypeError: x" }], CODES, SETTINGS);
    expect(groups(r, CODES, SETTINGS)).toMatchObject([{ fault: "failed", count: 1 }]);
  });
  it("counts carts with a code it does not know", () => {
    expect(check([{ ...tripled, code: "SUMMER" }, tripled], [none, none], CODES, SETTINGS).unknownCodes).toBe(1);
  });
});

describe("pasted carts", () => {
  it("round-trips the sample", () => {
    expect(parseCarts(JSON.stringify(carts))).toEqual(carts);
  });
  it("names the cart and the field that is wrong", () => {
    const broken = (edit: (c: any) => void) => {
      const c = structuredClone(tripled) as any;
      edit(c);
      return () => parseCarts(JSON.stringify([tripled, c]));
    };
    expect(broken((c) => delete c.lines)).toThrow(/Cart 2.*lines/);
    expect(broken((c) => (c.lines[0].quantity = 0))).toThrow(/Cart 2.*quantity/);
    expect(broken((c) => (c.lines[0].unitCost = "x"))).toThrow(/unitCost/);
    expect(broken((c) => (c.lines[0].cost.amountPerQuantity = null))).toThrow(/amountPerQuantity/);
    expect(broken((c) => c.lines.push(c.lines[0]))).toThrow(/same id/);
    expect(() => parseCarts("nope")).toThrow(/valid JSON/);
    expect(() => parseCarts("[]")).toThrow(/at least one/);
  });
});
