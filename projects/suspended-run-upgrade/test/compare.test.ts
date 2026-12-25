import { describe, expect, it } from "vitest";
import { type Call, type Covers, type Sleeper, compare } from "../server/compare.js";
import { parse } from "../server/definition.js";
import type { Dict } from "../server/resolve.js";
import { V3, V4 } from "../server/sample.js";
import { TOOLS } from "../server/tools.js";

const NOW = "2027-03-09T09:00:00.000Z";
const v3 = parse(V3);
const done = (step: string, kind: Sleeper["journal"][number]["kind"], input: Dict, output: Dict = { ok: true }) =>
  ({ step, kind, state: "done" as const, input, output, tokens: 0, by: "", at: NOW });

/** Order A-7121: $6,400, paid at 10%, contract 15%. At 18% the claim is $512, at the contract rate it is $320. */
function sleeper(waiting: "pay_ok" | "window" | "bill_ok", claimed = 18): Sleeper {
  const amount = (6400 * (claimed - 10)) / 100;
  const who = { creator: "slow.kitchen", order: "A-7121" };
  const payCard = { to: "finance", show: { ...who, pay: `$${amount}` }, releases: [{ step: "pay", tool: "payouts.send", input: { ...who, amount } }] };
  const billCard: Covers = {
    to: "brand team", show: { brand: "Ostra Cookware", order: "A-7121", charge: `$${amount}` },
    releases: [
      { step: "bill", tool: "invoices.add", input: { brand: "Ostra Cookware", order: "A-7121", amount } },
      { step: "tell", tool: "slack.post", input: { channel: "commission-help", text: `Order A-7121 is corrected, $${amount} paid.` } },
    ],
  };
  const text = `Paid 10%, agreed ${claimed}%`;
  const journal = [
    done("order", "read", { id: "A-7121" }, TOOLS["orders.get"].run({ id: "A-7121" })),
    done("claim", "model", { model: "small", task: "Find the commission rate the creator says they should get.", returns: { rate: "percent" }, text }, { rate: claimed }),
    done("sum", "read", { total: 6400, paid_rate: 10, rate: claimed }, { amount }),
  ];
  if (waiting !== "pay_ok") journal.push(done("pay_ok", "approval", payCard, { answer: "yes" }));
  if (waiting === "bill_ok") journal.push(done("window", "wait", { until: "2027-03-01" }), done("pay", "effect", { ...who, amount }));
  // An order whose return window is open, for the runs that sleep in it.
  if (waiting === "window") (journal[0].output as Dict).returns_until = "2027-03-19";
  return { waiting, input: { order: "A-7121", text }, journal, asked: waiting === "pay_ok" ? payCard : waiting === "bill_ok" ? billCard : null };
}

const call: Call = async (step, input) => {
  if (step.kind === "effect") throw new Error("a check must not touch anything outside");
  if (step.kind === "model") return { output: { rate: Number(/agreed (\d+)%/.exec(String(input.text))![1]) }, tokens: 500, by: "rules" };
  return { output: TOOLS[step.tool!].run(input), tokens: 0, by: "" };
};
const check = (source: string, run: Sleeper) => compare(v3, parse(source), run, call, NOW);
const fates = (o: Awaited<ReturnType<typeof check>>) => Object.fromEntries(o.marks.map((m) => [m.step, m.fate]));

describe("version 4 looks the rate up in the contract", () => {
  it("leaves an open question alone when the amount stays the same, and holds the money", async () => {
    const o = await check(V4, sleeper("pay_ok", 15));
    expect(o).toMatchObject({ verdict: "moves", waiting: "pay_ok", modelCalls: 0, changes: [] });
    expect(fates(o)).toMatchObject({ order: "kept", claim: "kept", contract: "new", sum: "kept", hold: "do", pay_ok: "asleep", pay: "ahead" });
    expect(o.effects).toEqual([{ step: "hold", tool: "payouts.hold", input: { creator: "slow.kitchen", order: "A-7121" } }]);
  });
  it("replaces an open question when the amount changes", async () => {
    const o = await check(V4, sleeper("pay_ok"));
    expect(o).toMatchObject({ verdict: "ask", waiting: "pay_ok" });
    expect(o.changes).toContainEqual({ what: "pay", from: "$512", to: "$320" });
    expect(o.asks!.releases[0].input.amount).toBe(320);
  });
  it("keeps a yes that is still true", async () => {
    const o = await check(V4, sleeper("window", 15));
    expect(o).toMatchObject({ verdict: "moves", waiting: "window", until: "2027-03-19T00:00:00.000Z" });
    expect(fates(o).pay_ok).toBe("kept");
  });
  it("takes back a yes that was given to another amount", async () => {
    const o = await check(V4, sleeper("window"));
    expect(o).toMatchObject({ verdict: "ask", waiting: "pay_ok" });
    expect(fates(o)).toMatchObject({ sum: "again", hold: "do", pay_ok: "back", window: "ahead" });
    expect(o.journal.map((e) => e.step)).not.toContain("pay_ok");
  });
  it("leaves a run on version 3 when it already paid another amount", async () => {
    const o = await check(V4, sleeper("bill_ok"));
    expect(o).toMatchObject({ verdict: "stays", effects: [] });
    expect(fates(o).pay).toBe("clash");
    expect(o.changes).toEqual([{ what: "amount", from: "512", to: "320" }]);
  });
  it("moves a paid run with the same amount, and skips the hold it missed", async () => {
    const o = await check(V4, sleeper("bill_ok", 15));
    expect(o).toMatchObject({ verdict: "moves", waiting: "bill_ok", effects: [] });
    expect(fates(o).hold).toBe("skipped");
  });
  it("does not hold money that is paid, unless the author says to skip it", async () => {
    const o = await check(V4.replace("    if_missed: skip\n", ""), sleeper("bill_ok", 15));
    expect(o.verdict).toBe("stays");
    expect(fates(o).hold).toBe("clash");
  });
});

describe("a wait", () => {
  it.each(["soon", "2027-13-45", "+200000-01-01T00:00:00Z"])("leaves a run where it is when the date is %s", async (date) => {
    const o = await check(V4.replace('wait: "{{order.returns_until}}"', `wait: "${date}"`), sleeper("window", 15));
    expect(o.verdict).toBe("stays");
    expect(o.reason).toContain("is not a date");
  });
});

describe("other edits", () => {
  const edit = (from: string, to: string) => {
    if (!V3.includes(from)) throw new Error(from);
    return V3.replace("version: 3", "version: 4").replace(from, () => to);
  };
  it("moves everything when nothing changed", async () => {
    for (const w of ["pay_ok", "window", "bill_ok"] as const) expect((await check(edit("x", "x").replace("version: 3", "version: 4"), sleeper(w))).verdict).toBe("moves");
  });
  it("takes a renamed step for a new one until it is told the old name", async () => {
    expect((await check(edit("id: pay\n", "id: pay_out\n"), sleeper("bill_ok"))).verdict).toBe("stays");
    const o = await check(edit("id: pay\n", "id: pay_out\n    was: pay\n"), sleeper("bill_ok"));
    expect(o.verdict).toBe("moves");
    expect(o.journal.map((e) => e.step)).toContain("pay_out");
  });
  it("asks a model again only when its task changed, and an equal answer changes nothing else", async () => {
    const o = await check(edit("Find the commission rate", "Find the rate"), sleeper("window"));
    expect(o).toMatchObject({ verdict: "moves", modelCalls: 1 });
    expect(fates(o)).toMatchObject({ claim: "again", sum: "kept", pay_ok: "kept" });
  });
  it("does not pass a yes on to another approver", async () => {
    expect((await check(edit("approval: finance", "approval: finance lead"), sleeper("window"))).verdict).toBe("ask");
  });
  it("counts everything a yes lets through, not just the card", async () => {
    const post = `  - id: news\n    tool: slack.post\n    with: { channel: wins, text: "Paid" }\n  - id: bill_ok\n`;
    expect((await check(edit("  - id: bill_ok\n", post), sleeper("window"))).verdict).toBe("ask");
    expect((await check(edit("is corrected", "is fixed"), sleeper("bill_ok"))).verdict).toBe("ask");
    expect((await check(edit("is corrected", "is fixed"), sleeper("window"))).verdict).toBe("moves");
  });
  it("counts a later step that decides what is paid", async () => {
    const source = (tool: string) => V3
      .replace("  - id: pay\n", `  - id: again\n    tool: commissions.difference\n    with: { total: "{{order.total}}", paid_rate: ${tool}, rate: "{{claim.rate}}" }\n  - id: pay\n`)
      .replace(/(payouts\.send\n.*amount: "\{\{)sum/, "$1again");
    const from = parse(source("10"));
    const card = { to: "finance", show: { creator: "slow.kitchen", order: "A-7121", pay: "$512" }, releases: [{ step: "pay", tool: "payouts.send", input: { creator: "slow.kitchen", order: "A-7121", amount: "{{again.amount}}" } }] };
    const run = sleeper("window");
    const first = await compare(v3, from, run, call, NOW);
    expect(first.verdict).toBe("ask");
    run.journal.find((e) => e.step === "pay_ok")!.input = first.asks as never;
    expect(first.asks).toMatchObject(card);
    expect((await compare(from, parse(source("10").replace("version: 3", "version: 4")), run, call, NOW)).verdict).toBe("moves");
    expect((await compare(from, parse(source("9").replace("version: 3", "version: 4")), run, call, NOW)).verdict).toBe("ask");
  });
  it("leaves a run alone when half of what a yes let through is done and the other half changes", async () => {
    // Without the brand's question, one yes lets the payment, the bill and the message through.
    const one = V3.replace(/  - id: bill_ok[\s\S]*?(?=  - id: bill\n)/, "  - id: bill_ok\n    wait: 2027-04-01\n");
    const run = sleeper("bill_ok");
    const yes = run.journal.find((e) => e.step === "pay_ok")!;
    yes.input = { ...(yes.input as Dict), releases: [...((yes.input as Covers).releases), ...run.asked!.releases] };
    run.asked = null;
    const to = (from: string, by: string) => compare(parse(one), parse(one.replace("version: 3", "version: 4").replace(from, by)), run, call, NOW);
    expect((await to("x", "x")).verdict).toBe("moves");
    const o = await to("is corrected", "is fixed");
    expect(o.verdict).toBe("stays");
    expect(o.reason).toContain("pay was done on this yes");
  });
  it("does not let a run past a question that version 4 no longer asks", async () => {
    const o = await check(edit(/  - id: pay_ok[\s\S]*?(?=  - id: window)/.exec(V3)![0], ""), sleeper("pay_ok"));
    // The window of this order is over, so the next step would be the payment.
    expect(o).toMatchObject({ verdict: "stays", effects: [] });
  });
  it("does not pay in the middle of a move when the payment now comes before the question", async () => {
    const pay = /  - id: pay\n[\s\S]*?(?=  - id: bill_ok)/.exec(V3)![0];
    const o = await check(edit(pay, "").replace("  - id: pay_ok\n", () => `${pay}  - id: pay_ok\n`), sleeper("pay_ok"));
    expect(o).toMatchObject({ verdict: "stays", effects: [] });
  });
  it("does not forget something that was done and is no longer in the definition", async () => {
    const pay = /  - id: pay\n[\s\S]*?(?=  - id: bill_ok)/.exec(V3)![0];
    expect((await check(edit(pay, ""), sleeper("bill_ok"))).verdict).toBe("stays");
    expect((await check(edit(pay, "").replace("steps:", "dropped: [pay]\nsteps:"), sleeper("bill_ok"))).verdict).toBe("moves");
  });
  it("asks a new question that comes before the place where the run sleeps", async () => {
    const extra = `  - id: lead_ok\n    approval: lead\n    show: { pay: "{{sum.amount}}" }\n    when: { value: "{{sum.amount}}", over: 400 }\n  - id: window\n`;
    const big = await check(edit("  - id: window\n", extra), sleeper("window"));
    expect(big).toMatchObject({ waiting: "lead_ok", verdict: "ask" });
    const small = await check(edit("  - id: window\n", extra), sleeper("window", 15));
    expect(small).toMatchObject({ verdict: "moves", waiting: "window" }); // $320 is not over 400
    expect((await check(edit("  - id: window\n", extra), sleeper("bill_ok"))).verdict).toBe("stays");
  });
  it("leaves a run where it is when it lacks a value or a tool refuses", async () => {
    const o = await check(edit(`with: { id: "{{input.order}}" }`, `with: { id: "{{input.number}}" }`).replaceAll("input: { ", `input: { number: "{{event.order}}", `), sleeper("window"));
    expect(o.verdict).toBe("stays");
    expect(o.reason).toContain("input.number");
    expect((await check(edit(`with: { id: "{{input.order}}" }`, `with: { id: "B-1" }`), sleeper("window"))).verdict).toBe("stays");
  });
});
