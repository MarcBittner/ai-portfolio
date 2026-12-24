import { describe, expect, it } from "vitest";
import { apply, applyAll, DEFAULTS, diagnose, ledger, packFromText, preview, summary, visits, type Claim, type Patch } from "./engine";
import { SAMPLE } from "./sample";
import { readWeek, type Files, type Week } from "./week";

/** Worked by hand: beef costs 5.00 a lb, a burger takes 0.5 lb, every store sells 100, so recipes need 50 lb.
 *  Opening 30 + one 40 lb case - closing 20 = 50 used. No gap. */
const CLEAN: Files = {
  stores: "store,warehouse\nA,North\nB,North\nC,South\n",
  items: "item,unit,cost,case_size,other_names\nBeef,lb,5,40,\n",
  packs: "code,item,warehouse,units_per_case,from\nGB,Beef,all,40,\n",
  invoices: ["store,invoice,date,code,description,cases,price_per_case",
    ...["A", "B", "C"].map((s, i) => `${s},10${i},2026-12-08,GB,BEEF 80/20 4/10LB,1,200`)].join("\n"),
  orders: "store,order,date,code,cases,invoice\n",
  transfers: "transfer,date,item,qty,from_store,to_store,sent_posted,received_posted\n",
  counts: "store,item,opening_qty,opening_unit,closing_qty,closing_unit\nA,Beef,30,lb,20,lb\nB,Beef,30,lb,20,lb\nC,Beef,30,lb,20,lb\n",
  sales: "store,menu_item,sold\nA,Burger,100\nB,Burger,100\nC,Burger,100\n",
  recipes: "menu_item,item,qty\nBurger,Beef,0.5\n",
  waste: "store,date,item,qty,reason\n",
  notes: "note,store,date,text\n",
};
const make = (change: Partial<Files> = {}): Week => {
  const { week, problems } = readWeek({ ...CLEAN, ...change });
  expect(problems).toEqual([]);
  return week!;
};
const swap = (file: keyof Files, ...pairs: [string, string][]) => ({ [file]: pairs.reduce((t, [a, b]) => {
  expect(t).toContain(a);
  return t.replace(a, b);
}, CLEAN[file]) });
const at = (w: Week, store: string, claims: Claim[] = [], item = "Beef") => diagnose(w, DEFAULTS, claims).find((f) => f.store === store && f.item === item)!;

describe("the ledger of one item in one store", () => {
  it("is opening + received + in - out - closing, against recipes and logged waste", () => {
    const l = ledger(make({ ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,12,lb"]), waste: CLEAN.waste + "A,2026-12-09,Beef,3,dropped\n" }), "A", "Beef");
    expect([l.opening, l.received, l.closing, l.used, l.recipes, l.waste, l.gap]).toEqual([30, 40, 12, 58, 50, 3, 5]);
  });
  it("has no gap in a clean week, and says so", () => {
    expect(diagnose(make(), DEFAULTS, []).map((f) => [f.gap, f.verdict])).toEqual([[0, "ok"], [0, "ok"], [0, "ok"]]);
  });
});

describe("pack size on the invoice text", () => {
  it("reads the pack and not the lean ratio or the piece count", () => {
    expect(packFromText("BEEF GRND 80/20 4/5LB", "lb")).toBe(20);
    expect(packFromText("CHIX WING JMB 6-8CT 4/10#", "lb")).toBe(40);
    expect(packFromText("AVOCADO HASS 48CT", "each")).toBe(48);
    expect(packFromText("SHRIMP 16/20 5X2 LB", "lb")).toBe(10);
    expect(packFromText("BUTTER 36/8OZ", "lb")).toBe(18);
    expect(packFromText("BEEF GRND 80/20", "lb")).toBeNull();
    expect(packFromText("AVOCADO HASS 48CT", "lb")).toBeNull();
  });

  // Stores A and B got a 20 lb case at half the price. The shared list still turns it into 40 lb.
  const north = make({
    ...swap("invoices", ["A,100,2026-12-08,GB,BEEF 80/20 4/10LB,1,200", "A,100,2026-12-08,GB,BEEF 80/20 4/5LB,1,100"], ["B,101,2026-12-08,GB,BEEF 80/20 4/10LB,1,200", "B,101,2026-12-08,GB,BEEF 80/20 4/5LB,1,100"]),
    ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,50,lb,20,lb"], ["B,Beef,30,lb,20,lb", "B,Beef,50,lb,20,lb"]),
  });
  it("explains 20 missing lb with the text and the price as two proofs", () => {
    const f = at(north, "A");
    expect([f.gap, f.dollars, f.remaining, f.verdict]).toEqual([20, 100, 0, "paperwork"]);
    expect(f.docs[0].patch).toEqual({ kind: "pack", code: "GB", item: "Beef", warehouse: "North", units: 20, from: "2026-12-08" });
    expect(f.docs[0].evidence.join(" ")).toMatch(/4\/5LB.*\$5\.00/);
  });
  it("refuses the fix for every store, because the South store would open a new gap", () => {
    const patch = at(north, "A").docs[0].patch as Extract<Patch, { kind: "pack" }>;
    const all = preview(north, { ...patch, warehouse: "all" }, DEFAULTS);
    expect(all.blocked).toBe(true);
    expect(all.rows.map((r) => [r.store, r.before, r.after, r.effect])).toEqual([["A", 20, 0, "closes"], ["B", 20, 0, "closes"], ["C", 0, -20, "opens"]]);
    const right = preview(north, patch, DEFAULTS);
    expect(right.blocked).toBe(false);
    expect(right.rows.map((r) => r.effect)).toEqual(["closes", "closes", "same"]);
    const narrow = preview(north, { ...patch, warehouse: "store:A" }, DEFAULTS);
    expect(narrow.rows.map((r) => r.effect)).toEqual(["closes", "missed", "same"]);
  });
  it("is only a question when the price does not agree with the text", () => {
    const w = make({ ...swap("invoices", ["4/10LB,1,200", "4/5LB,1,200"]), ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,50,lb,20,lb"]) });
    const f = at(w, "A");
    expect(f.docs).toEqual([]);
    expect([f.verdict, f.questions.map((q) => q.patch.kind)]).toEqual(["ask", ["pack"]]);
  });
  it("leaves deliveries before the change on the old size", () => {
    const w = make({
      invoices: CLEAN.invoices + "\nA,140,2026-12-10,GB,BEEF 80/20 4/5LB,1,100\n",
      ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,10,lb,20,lb"]),
    });
    expect(at(w, "A").docs[0].patch).toMatchObject({ from: "2026-12-10" });
    expect([at(w, "A").gap, at(w, "A").remaining]).toEqual([20, 0]);
  });
});

describe("other papers that prove an error", () => {
  it("finds one invoice entered twice under 100 and 0100, not a second order at the same price", () => {
    const twice = make({ invoices: CLEAN.invoices + "\nA,0100,2026-12-09,GB,BEEF 80/20 4/10LB,1,200\n" });
    expect([at(twice, "A").gap, at(twice, "A").remaining, at(twice, "A").verdict]).toEqual([40, 0, "paperwork"]);
    const again = make({ invoices: CLEAN.invoices + "\nA,177,2026-12-09,GB,BEEF 80/20 4/10LB,1,200\n" });
    expect([at(again, "A").docs.length, at(again, "A").verdict]).toEqual([0, "real"]);
  });
  it("posts the missing half of a transfer", () => {
    const w = make({ transfers: CLEAN.transfers + "T1,2026-12-09,Beef,10,A,B,yes,no\n", ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,10,lb"], ["B,Beef,30,lb,20,lb", "B,Beef,30,lb,30,lb"]) });
    expect([at(w, "A").gap, at(w, "B").gap, at(w, "B").remaining, at(w, "B").verdict]).toEqual([0, -10, 0, "paperwork"]);
  });
  it("gives a till name without a recipe the recipe of the dish it contains", () => {
    const w = make({ sales: CLEAN.sales + "A,Burger Lunch Deal,40\n", ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,50,lb,20,lb"]) });
    expect([at(w, "A").gap, at(w, "A").remaining]).toEqual([20, 0]);
  });
  it("shows an error that a small gap was hiding", () => {
    // A double invoice adds 40 lb, and 40 lb more on the shelf hides it.
    const w = make({ invoices: CLEAN.invoices + "\nA,0100,2026-12-09,GB,BEEF 80/20 4/10LB,1,200\n", ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,60,lb"]) });
    const f = at(w, "A");
    expect([f.gap, f.remaining, f.verdict, f.hidden]).toEqual([0, -40, "ask", true]);
  });
});

describe("when no paper settles it", () => {
  // A is 38 lb short, B has 38 lb too much, and A's closing count of 1 would fit "1 case" (40 lb) as well.
  const w = make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,19,lb,1,lb"], ["B,Beef,30,lb,20,lb", "B,Beef,30,lb,58,lb"]));
  const two = applyAll(w, []);
  it("asks when two explanations fit, and never picks one", () => {
    // 19 + 40 - 1 = 58 used, 8 missing: neither fits yet, so make the shortage 38.
    const short = make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,49,lb,1,lb"], ["B,Beef,30,lb,20,lb", "B,Beef,30,lb,58,lb"]));
    const f = at(short, "A");
    expect(f.gap).toBe(38);
    expect(f.verdict).toBe("ask");
    expect(f.questions.map((q) => q.patch.kind).sort()).toEqual(["add_transfer", "count_unit"]);
    expect(at(two, "A").verdict).toBe("real");
  });
  it("lets a note settle it only when both stores' numbers agree", () => {
    const short = make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,49,lb,1,lb"], ["B,Beef,30,lb,20,lb", "B,Beef,30,lb,58,lb"]));
    const claim: Claim = { note: "N1", store: "A", kind: "transfer", item: "Beef", qty: 1, unit: "case", from_store: "A", to_store: "B", quote: "sent a case of beef to B" };
    const f = at(short, "A", [claim]);
    expect([f.verdict, f.remaining]).toEqual(["paperwork", -2]);
    expect(at(short, "B", [claim]).remaining).toBe(2);
    const wrong = at(short, "A", [{ ...claim, to_store: "C" }]);
    expect(wrong.verdict).toBe("ask");
    expect(wrong.notes[0]).toMatchObject({ accepted: false });
  });
  it("asks whether an order without an invoice arrived, and closes the gap on a yes", () => {
    const late = make({ orders: CLEAN.orders + "A,O1,2026-12-09,GB,1,\n", ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,60,lb"]) });
    const f = at(late, "A");
    expect([f.gap, f.verdict, f.questions[0].patch.kind]).toEqual([-40, "ask", "accrue"]);
    expect(at(apply(late, f.questions[0].patch), "A").verdict).toBe("ok");
  });
  it("calls food really gone when nothing closes the gap, with the portion it would mean", () => {
    const f = at(make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,15,lb"])), "A");
    expect([f.gap, f.verdict]).toEqual([5, "real"]);
    // 55 lb over 100 burgers is 0.55 lb: 8.8 oz where the recipe says 8.
    expect(f.portion).toEqual({ dish: "Burger", recipe: "8.0 oz", would: "8.8 oz", plausible: true });
    expect(f.ruledOut.length).toBeGreaterThan(0);
  });
  it("works out the portion when the best seller only just got its recipe", () => {
    const w = make({ sales: CLEAN.sales.replace("A,Burger,100", "A,Burger,40\nA,Burger Lunch Deal,60"), ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,15,lb"]) });
    expect(at(w, "A").portion).toMatchObject({ dish: "Burger Lunch Deal", would: "8.8 oz" });
  });
  it("takes logged waste from a note and leaves the rest as real", () => {
    const f = at(make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,5,lb"])), "A", [{ note: "N1", store: "A", kind: "waste", item: "Beef", qty: 6, unit: "lb", from_store: "", to_store: "", quote: "dumped 6 lb of beef" }]);
    expect([f.gap, f.remaining, f.verdict]).toEqual([15, 9, "real"]);
  });
  it("refuses a note about a delivery that the counts contradict", () => {
    const claim: Claim = { note: "N1", store: "A", kind: "delivery", item: "Beef", qty: 1, unit: "case", from_store: "", to_store: "", quote: "1 case of beef, no invoice" };
    const f = at(make({ orders: CLEAN.orders + "A,O1,2026-12-09,GB,1,\n" }), "A", [claim]);
    expect([f.verdict, f.notes[0].accepted]).toEqual(["ok", false]);
  });
  it("refuses a small transfer that moves the counts the wrong way, also inside the limit", () => {
    const claim: Claim = { note: "N1", store: "A", kind: "transfer", item: "Beef", qty: 1, unit: "lb", from_store: "A", to_store: "B", quote: "sent 1 lb of beef to B" };
    expect(at(make(), "A", [claim]).notes[0].accepted).toBe(false);
  });
  it("does not count waste twice when the log already has it", () => {
    const w = make({ ...swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,5,lb"]), waste: CLEAN.waste + "A,2026-12-09,Beef,6,warm\n" });
    const f = at(w, "A", [{ note: "N1", store: "A", kind: "waste", item: "Beef", qty: 6, unit: "lb", from_store: "", to_store: "", quote: "dumped 6 lb of beef" }]);
    expect([f.gap, f.remaining, f.notes[0].accepted]).toEqual([9, 9, false]);
  });
  it("follows the limit the reader sets", () => {
    const w5 = make(swap("counts", ["A,Beef,30,lb,20,lb", "A,Beef,30,lb,15,lb"]));
    expect(diagnose(w5, { pct: 10, floor: 0 }, [])[0].verdict).toBe("ok");
    expect(diagnose(w5, { pct: 9, floor: 0 }, [])[0].verdict).toBe("real");
    expect(diagnose(w5, { pct: 0, floor: 26 }, [])[0].verdict).toBe("ok");
  });
});

describe("the sample week", () => {
  const { week, problems } = readWeek(SAMPLE);
  const claims: Claim[] = [
    { note: "N1", store: "Harbor St", kind: "delivery", item: "Fries", qty: 3, unit: "case", from_store: "", to_store: "", quote: "" },
    { note: "N3", store: "Elm Ave", kind: "transfer", item: "Chicken wings", qty: 2, unit: "case", from_store: "Elm Ave", to_store: "Mill Rd", quote: "" },
    { note: "N5", store: "Lakeside", kind: "waste", item: "Salmon", qty: 10, unit: "lb", from_store: "", to_store: "", quote: "" },
  ];
  const verdicts = (c: Claim[]) => Object.fromEntries(diagnose(week!, DEFAULTS, c).filter((f) => f.verdict !== "ok").map((f) => [`${f.store}/${f.item}`, f.verdict]));
  it("finds every planted error and nothing else", () => {
    expect(problems).toEqual([]);
    expect(verdicts([])).toEqual({
      "Harbor St/Ground beef": "paperwork", "Elm Ave/Ground beef": "paperwork", "Mill Rd/Ground beef": "paperwork",
      "Lakeside/Ground beef": "paperwork", "Union Sq/Ground beef": "paperwork", "Union Sq/Mozzarella": "paperwork", "Union Sq/Fries": "paperwork",
      "Airport/Bacon": "paperwork", "Elm Ave/Chicken wings": "ask", "Mill Rd/Chicken wings": "ask", "Harbor St/Fries": "ask", "Airport/Avocado": "ask",
      "Harbor St/Chicken wings": "real", "Lakeside/Salmon": "real", "Union Sq/Bacon": "real",
    });
    expect(diagnose(week!, DEFAULTS, []).find((f) => f.store === "Elm Ave" && f.item === "Chicken wings")!.questions).toHaveLength(2);
  });
  it("needs only the avocado count and the real losses after the notes are read", () => {
    const left = Object.entries(verdicts(claims)).filter(([, v]) => v !== "paperwork").map(([k]) => k);
    expect(left.sort()).toEqual(["Airport/Avocado", "Harbor St/Chicken wings", "Lakeside/Salmon", "Union Sq/Bacon"]);
  });
  it("splits the missing dollars with nothing lost or counted twice", () => {
    const f = diagnose(week!, DEFAULTS, claims);
    const s = summary(f);
    expect(s.paperwork + s.ask + s.real).toBeCloseTo(s.missing, 6);
    expect(s.missing).toBeCloseTo(f.filter((x) => !x.hidden && x.verdict !== "ok" && x.gap > 0).reduce((t, x) => t + x.dollars, 0), 6);
    expect(visits(f)[0].dollars).toBeGreaterThanOrEqual(visits(f)[1].dollars);
  });
  it("goes from 2354 to 1253 to 418 dollars along the guided path", () => {
    const all = diagnose(week!, DEFAULTS, claims).flatMap((f) => f.docs).map((d) => d.patch);
    const pack = all.find((p) => p.kind === "pack")!;
    const missing = (w: Week) => Math.round(summary(diagnose(w, DEFAULTS, [])).missing);
    expect([missing(week!), missing(apply(week!, pack)), missing(applyAll(week!, [...new Map(all.map((p) => [JSON.stringify(p), p])).values()]))]).toEqual([2354, 1253, 418]);
  });
  it("ends with only real losses when every proven fix is applied", () => {
    const fixes = diagnose(week!, DEFAULTS, claims).flatMap((f) => [...f.docs, ...f.questions]).map((d) => d.patch);
    const unique = [...new Map(fixes.map((p) => [JSON.stringify(p), p])).values()];
    const after = diagnose(applyAll(week!, unique), DEFAULTS, []).filter((f) => f.verdict !== "ok");
    expect(after.map((f) => f.verdict)).toEqual(["real", "real", "real"]);
  });
});
