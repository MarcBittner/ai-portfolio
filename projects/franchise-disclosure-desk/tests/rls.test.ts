import { afterAll, beforeEach, describe, expect, it } from "vitest";
import { asUser, end, reset } from "../lib/db";
import * as desk from "../lib/desk";

const DANA = "20000000-0000-0000-0000-000000000003";
const THEO = "20000000-0000-0000-0000-000000000005";
const DRAFT = "30000000-0000-0000-0000-000000000001";
const PUBLISHED = "30000000-0000-0000-0000-000000000002";
const ITEM19 = "40000000-0000-0000-0000-000000000019";

beforeEach(reset);
afterAll(end);

describe("each party reads only its slice", () => {
  it("gives counsel both kinds of note and the brand only the shared one", async () => {
    const audiences = async (user: string) => (await desk.view(user, DRAFT)).notes.filter((n) => n.item_id === ITEM19).map((n) => n.audience).sort();
    expect(await audiences(desk.COUNSEL)).toEqual(["brand_and_counsel", "counsel_only"]);
    expect(await audiences(desk.OWNER)).toEqual(["brand_and_counsel"]);
  });

  it("gives a candidate the published document, their state's addendum and no notes", async () => {
    const seen = await desk.view(DANA, DRAFT);
    expect(seen.docs.map((d) => d.id)).toEqual([PUBLISHED]);
    expect(seen.items).toHaveLength(4);
    expect(seen.addenda.map((a) => a.state)).toEqual(["California"]);
    expect(seen.notes).toEqual([]);
    expect(seen.deliveries.map((d) => d.candidate_id)).toEqual([DANA]);
  });

  it("gives another brand nothing, and an unknown user nothing", async () => {
    expect((await desk.view(THEO, DRAFT)).docs.map((d) => d.brand)).toEqual(["Northline Fitness"]);
    const rows = await asUser(null, async (db) => (await db.query("select id from app.items union all select id from app.notes")).rowCount);
    expect(rows).toBe(0);
  });

  it("builds the access table from real queries", async () => {
    const people = await desk.seats();
    const table = await desk.matrix(DRAFT, [desk.COUNSEL, DANA].map((id) => people.find((p) => p.id === id)!));
    expect(table!.rows.every((r) => r.cells[0] && !r.cells[1])).toBe(true);
  });
});

describe("writes are refused by the database", () => {
  it("lets only counsel approve", async () => {
    await expect(desk.decide(desk.OWNER, ITEM19, true, "")).rejects.toThrow("Only counsel");
    await expect(desk.decide(THEO, ITEM19, true, "")).rejects.toThrow("0 rows changed");
    await expect(desk.decide(DANA, ITEM19, true, "")).rejects.toThrow("0 rows changed");
  });

  it("blocks forged notes and self-granted access", async () => {
    await expect(asUser(desk.OWNER, (db) => db.query("insert into app.notes (item_id, author_id, audience, body) values ($1, $2, 'counsel_only', 'x')", [ITEM19, desk.OWNER]))).rejects.toThrow("row-level security");
    await expect(asUser(THEO, (db) => db.query("insert into app.memberships values ($1, '10000000-0000-0000-0000-000000000001', 'counsel')", [THEO]))).rejects.toThrow("permission denied");
    await expect(desk.deliver(THEO, PUBLISHED, DANA)).rejects.toThrow("row-level security");
  });

  it("publishes only when every item is approved, then locks the text", async () => {
    await expect(desk.publish(desk.COUNSEL, DRAFT)).rejects.toThrow("Every item");
    await expect(desk.deliver(desk.OWNER, DRAFT, DANA)).rejects.toThrow("published");
    await desk.decide(desk.COUNSEL, ITEM19, false, "Remove the earnings claim.");
    await desk.saveText(desk.OWNER, ITEM19, "We do not make any financial performance representations.");
    await desk.sendToCounsel(desk.OWNER, ITEM19);
    await desk.decide(desk.COUNSEL, ITEM19, true, "");
    await desk.publish(desk.COUNSEL, DRAFT);
    await expect(desk.saveText(desk.OWNER, ITEM19, "changed")).rejects.toThrow("locked");
    await desk.deliver(desk.OWNER, DRAFT, DANA);
    const sent = (await desk.view(DANA, DRAFT)).deliveries[0];
    await desk.acknowledge(DANA, sent.id);
    await expect(desk.acknowledge(DANA, sent.id)).rejects.toThrow("already recorded");
  });

  it("drops the approval when approved text is edited", async () => {
    await desk.saveText(desk.OWNER, "40000000-0000-0000-0000-000000000005", "The fee is $36,000.");
    const item = (await desk.view(desk.OWNER, DRAFT)).items.find((i) => i.number === 5)!;
    expect(item.status).toBe("drafted");
  });

  it("reports the probe honestly for each seat", async () => {
    expect((await desk.probe(desk.OWNER)).join(" ")).toMatch(/0 rows returned.*Only counsel/);
    expect((await desk.probe(desk.COUNSEL)).join(" ")).toMatch(/1 row returned.*Rolled back/);
  });
});

describe("a new brand", () => {
  it("signs up to a drafted document that nobody else can read", async () => {
    const owner = await desk.signUp("Harbor Taco Club", "Sam Ortiz", 30000, 5, 180000, 320000);
    const mine = await desk.view(owner);
    expect(mine.docs).toHaveLength(1);
    expect(mine.items.map((i) => i.number)).toEqual([5, 6, 7, 19]);
    expect((await desk.view(desk.OWNER)).docs.map((d) => d.brand)).not.toContain("Harbor Taco Club");
    expect((await desk.funnel())[0]).toMatchObject({ brand: "Harbor Taco Club", counsel: null });
    await expect(desk.signUp("Harbor Taco Club", "Sam Ortiz", 1, 1, 1, 2)).rejects.toThrow("taken");
  });

  it("counts the waiting period in full days", () => {
    expect(desk.earliestSigning(new Date("2027-01-01T12:00:00Z")).toISOString().slice(0, 10)).toBe("2027-01-16");
  });
});
