import type pg from "pg";
import { connect, readShop, reset } from "../src/server/db";
import { Desk } from "../src/server/desk";
import { api } from "../src/server/graphql";

let pool: pg.Pool;
let desk: Desk;
beforeAll(() => { pool = connect(process.env.DATABASE_URL); desk = new Desk(pool, null); });
beforeEach(() => reset(pool));
afterAll(() => pool.end());

const [ava, priya, dana] = [1, 2, 8];
const row = async (id: number) => (await desk.view()).rows.find((r) => r.clientId === id);
const send = async (id: number, sku: string) => desk.send(id, sku, (await desk.draft(id, sku, false)).text);

test("the sample puts four clients first, two in wait and four out", async () => {
  const { rows } = await desk.view();
  const names = (g: string) => rows.filter((r) => r.group === g).map((r) => r.clientId).sort((a, b) => a - b);
  expect([names("NOW"), names("WAITS"), names("NOT_NOW")]).toEqual([[1, 3, 4, 8], [2, 9], [5, 6, 7, 10]]);
});

test("a held coat is sold: the promise breaks, the other store repairs it, the client is told", async () => {
  expect(await send(ava, "LINDEN-M")).toMatchObject({ ok: true, message: expect.stringContaining("until Fri 13 Nov, 18:00") });
  await desk.reportStock("till-1", "LINDEN-M", -1);
  const broken = await row(ava);
  expect(broken?.group).toBe("BROKEN");
  expect(await desk.move(broken?.offerId ?? 0)).toMatchObject({ ok: true, message: expect.stringContaining("Sat 14 Nov") });
  expect((await row(ava))?.group).toBe("UPDATE");
  expect((await desk.draft(ava, "LINDEN-M", false)).text).toContain("Saturday");
  expect((await send(ava, "LINDEN-M")).ok).toBe(true);
  expect((await row(ava))?.reason).toContain("On hold until Mon 16 Nov");
  expect(await desk.move(broken?.offerId ?? 0)).toMatchObject({ ok: false });
});

test("a piece on the way is offered to the next client only when it has arrived", async () => {
  await send(ava, "LINDEN-M");
  await desk.reportStock("till-1", "LINDEN-M", -1);
  const offer = (await row(ava))?.offerId ?? 0;
  await desk.move(offer);
  expect((await readShop(pool)).onHand["LINDEN-M"]).toBe(0);
  await desk.reply(offer, "NO");
  expect((await row(priya))?.group).toBe("WAITS");
  await desk.nextDay();
  expect((await row(priya))?.group).toBe("WAITS");
  await desk.nextDay();                                    // Saturday 18:00, the piece came in at 10:00
  expect((await row(priya))?.group).toBe("NOW");
});

test("with none in the other store an apology is left, and closes the promise", async () => {
  await send(4, "TERN-38");
  await desk.reportStock("till-2", "TERN-38", -2);
  const broken = await row(4);
  expect(await desk.move(broken?.offerId ?? 0)).toMatchObject({ ok: false, message: expect.stringContaining("none free either") });
  expect((await desk.draft(4, "TERN-38", false)).text).toContain("I am sorry");
  expect((await send(4, "TERN-38")).message).toContain("closed with an apology");
  expect((await row(4))?.group).toBe("NOT_NOW");
});

test("a no, or silence until closing time, passes the piece to the next in line", async () => {
  await send(ava, "LINDEN-M");
  expect((await row(priya))?.group).toBe("WAITS");
  await desk.reply((await row(ava))?.offerId ?? 0, "NO");
  expect((await row(priya))?.group).toBe("NOW");
  await send(dana, "FENNEL-S");
  expect((await desk.nextDay()).message).toContain("The hold for Dana ran out");
  expect((await row(9))?.group).toBe("NOW");
});

test("the same till report twice counts once, and reports may arrive in any order", async () => {
  await desk.reportStock("till-9", "LINDEN-L", -1);
  expect((await desk.reportStock("till-9", "LINDEN-L", -1)).message).toContain("counted already");
  await desk.reportStock("truck-1", "LINDEN-L", 3);
  expect((await readShop(pool)).onHand["LINDEN-L"]).toBe(2);
});

test("two associates pressing Send in the same moment make one promise", async () => {
  const text = (await desk.draft(ava, "LINDEN-M", false)).text;
  const other = new Desk(pool, null);
  for (let i = 0; i < 10; i++) {
    await reset(pool);
    const results = await Promise.all([desk.send(ava, "LINDEN-M", text), other.send(ava, "LINDEN-M", text)]);
    expect(results.filter((r) => r.ok)).toHaveLength(1);
    expect(results.find((r) => !r.ok)?.message).toContain("was texted a moment ago");
    expect((await pool.query("SELECT 1 FROM message")).rowCount).toBe(1);
  }
});

test("a text sent from an old page is refused when the turn or the facts have changed", async () => {
  const text = (await desk.draft(ava, "LINDEN-M", false)).text;
  await desk.reportStock("till-3", "LINDEN-M", -1);
  expect(await desk.send(ava, "LINDEN-M", text)).toMatchObject({ ok: false, message: expect.stringContaining("None in the store") });
  const wrong = await desk.send(dana, "FENNEL-S", "Hi Dana, the Fennel cardigan is here, 20% off until Friday.");
  expect(wrong).toMatchObject({ ok: false, flags: [{ quote: "20% off" }] });
  expect((await pool.query("SELECT 1 FROM message")).rowCount).toBe(0);
});

test("a reader's own request joins the line, and wrong input is explained", async () => {
  const add = (extra = {}) => desk.addRequest({ name: "Kai Moreno", sku: "LINDEN-M", askedOn: "2026-10-30", textsOk: true, spend: 100, ...extra });
  expect((await add()).ok).toBe(true);
  expect((await desk.view()).rows.find((r) => r.group === "NOW" && r.sku === "LINDEN-M")?.clientId).toBe(11);
  expect((await add()).message).toContain("already");
  for (const bad of [{ name: " " }, { sku: "HAT" }, { askedOn: "2026-02-31" }, { askedOn: "2027-01-01" }, { spend: -1 }]) expect((await add({ name: "Someone Else", ...bad })).ok).toBe(false);
});

test("the GraphQL answer carries the outcome and the new desk together", async () => {
  const yoga = api(pool, desk, false);
  const ask = async (query: string) => (await yoga.fetch("http://desk/graphql", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query }) })).json();
  const { data } = await ask('mutation { setOrder(order: BUYS_MOST) { ok desk { order rows { group client { name } piece { sku } } } } }');
  expect(data.setOrder.desk.rows.find((r: { piece: { sku: string } }) => r.piece.sku === "LINDEN-M").client.name).toBe("Priya Nair");
  expect((await ask('{ draft(clientId: 99, sku: "LINDEN-M", useAi: false) { text } }')).errors[0].message).toContain("not in line");
});
