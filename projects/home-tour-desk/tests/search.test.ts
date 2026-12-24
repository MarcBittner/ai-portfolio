import { describe, expect, it } from "vitest";
import { HOMES } from "../src/server/homes";
import { DEFAULT_MONEY, monthlyCost, parseRules, readQuery, search } from "../src/server/search";

const reply = (content: string) => (async () => new Response(JSON.stringify({ model: "m", choices: [{ message: { content } }] }))) as unknown as typeof fetch;

describe("search", () => {
  it("works out a monthly cost whose parts add up, and falls with a larger down payment", () => {
    const home = HOMES.find((h) => h.kind === "buy")!;
    const cost = monthlyCost(home, DEFAULT_MONEY);
    expect(cost.total).toBe(cost.parts.reduce((s, p) => s + p.amount, 0));
    expect(monthlyCost(home, { downPayment: 200000, ratePct: 6.5 }).total).toBeLessThan(cost.total);
  });

  it("filters on monthly cost and sorts by it", () => {
    const found = search({ kind: "buy", maxMonthly: 3000 }, DEFAULT_MONEY);
    expect(found.length).toBeGreaterThan(0);
    expect(found.every((h) => h.cost.total <= 3000)).toBe(true);
    expect(found.map((h) => h.cost.total)).toEqual([...found.map((h) => h.cost.total)].sort((a, b) => a - b));
  });

  it("reads plain English with rules", () => {
    expect(parseRules("2 bed to rent under $2,500 with a dog")).toEqual({ kind: "rent", minBeds: 2, maxMonthly: 2500, pets: true });
    expect(parseRules("buy near Dockside, 3br, up to 4k, garage")).toEqual({ kind: "buy", minBeds: 3, maxMonthly: 4000, area: "Dockside", parking: true });
  });

  it("drops limits a model invents and uses rules when the reply is unusable", async () => {
    const model = await readQuery("2 bed to rent", "http://x", reply('{"kind":"rent","minBeds":2,"maxMonthly":100,"area":"Dockside"}'));
    expect(model).toMatchObject({ readBy: "model", filters: { kind: "rent", minBeds: 2 } });
    expect(model.filters.maxMonthly).toBeUndefined();
    expect(model.filters.area).toBeUndefined();
    expect((await readQuery("2 bed", "http://x", reply("sorry"))).readBy).toBe("rules");
    expect((await readQuery("2 bed", undefined)).readBy).toBe("rules");
  });
});

describe("sample data", () => {
  it("answers the example search on the first screen with several homes", () => {
    expect(search(parseRules("2 bed to rent under $2,800 with a dog"), DEFAULT_MONEY).length).toBeGreaterThanOrEqual(3);
  });
});
