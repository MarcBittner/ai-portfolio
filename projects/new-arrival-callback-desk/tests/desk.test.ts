import type pg from "pg";
import { connect, readShop, reset } from "../src/server/db";
import { Desk } from "../src/server/desk";
import { Desks } from "../src/server/desks";
import { api } from "../src/server/graphql";

let pool: pg.Pool;
let desk: Desk;
beforeAll(async () => { pool = connect(process.env.DATABASE_URL); await pool.query("DROP SCHEMA IF EXISTS callback_desk CASCADE"); desk = new Desk(pool, null); });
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
  // The apology says "I will text you if one comes in", so the client stays in line and is offered the next one.
  expect((await row(4))?.group).toBe("WAITS");
  await desk.reportStock("truck-2", "TERN-38", 1);
  expect((await row(4))?.group).toBe("NOW");
});

test("a client who said yes and did not come is not recorded as silent", async () => {
  await send(ava, "LINDEN-M");
  await desk.reply((await row(ava))?.offerId ?? 0, "YES");
  await desk.nextDay();
  expect((await row(ava))?.reason).toBe("Said yes and did not come in before the hold ended.");
});

test("a broken promise is still there the next day", async () => {
  await send(ava, "LINDEN-M");
  await desk.reportStock("till-1", "LINDEN-M", -1);
  expect((await desk.nextDay()).message).toContain("No hold ran out");
  expect((await row(ava))?.group).toBe("BROKEN");
});

test("a client who was not told the new day is still owed the update after the piece arrived, and gets a full day", async () => {
  await send(ava, "LINDEN-M");
  await desk.reportStock("till-1", "LINDEN-M", -1);
  await desk.move((await row(ava))?.offerId ?? 0);
  for (let i = 0; i < 4; i++) await desk.nextDay();       // Monday 18:00, the end of the longer hold
  expect((await row(ava))?.group).toBe("UPDATE");
  expect((await desk.draft(ava, "LINDEN-M", false)).text).toContain("until Tuesday");
  expect((await send(ava, "LINDEN-M")).ok).toBe(true);
  expect((await row(ava))?.reason).toBe("Texted. On hold until Tue 17 Nov, no answer yet.");
});

test("the client buys the held piece: no promise breaks, stock and spend move, and the result is counted", async () => {
  await send(ava, "LINDEN-M");
  const offer = (await row(ava))?.offerId ?? 0;
  expect((await desk.reply(offer, "BOUGHT")).message).toBe("Ava bought the Linden wool coat, size M. The hold is closed.");
  expect((await row(ava))).toMatchObject({ group: "NOT_NOW", reason: "Bought it in the store on Thu 12 Nov." });
  const { shop, result } = await desk.view();
  expect(shop.onHand["LINDEN-M"]).toBe(0);
  expect(shop.clients.find((c) => c.id === ava)?.spendCents).toBe(64000 + 42000);
  expect(result).toEqual({ offers: 1, bought: 1, boughtCents: 42000 });
  expect((await desk.reply(offer, "BOUGHT")).ok).toBe(false);
});

test("a piece that is sold or still on the way cannot be bought by the client it was promised to", async () => {
  await send(ava, "LINDEN-M");
  const offer = (await row(ava))?.offerId ?? 0;
  await desk.reportStock("till-1", "LINDEN-M", -1);
  expect((await desk.reply(offer, "BOUGHT")).ok).toBe(false);
  await desk.move(offer);
  await send(ava, "LINDEN-M");
  expect((await desk.reply(offer, "BOUGHT")).ok).toBe(false);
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

test("a new client who did not agree to texts is not said to have replied STOP", async () => {
  await desk.addRequest({ name: "Kai Moreno", sku: "LINDEN-M", askedOn: "2026-10-30", textsOk: false, spend: 0 });
  expect(await row(11)).toMatchObject({ group: "NOT_NOW", reason: "Has not agreed to texts. Tell them in the store." });
});

test.each(["Dr. Reyes", "Kai2", "Linden Shaw", "Sun Park", "(Al) Bo"])("the house wording to %s can be sent", async (name) => {
  await desk.addRequest({ name, sku: "FENNEL-M", askedOn: "2026-10-30", textsOk: true, spend: 0 });
  expect(await send(11, "FENNEL-M")).toMatchObject({ ok: true, flags: [] });
});

test("each visitor has a desk of their own, a second tab shares it, and a lost desk is explained", async () => {
  const desks = new Desks(pool, null, 2);
  const [one, two, three] = ["1", "2", "3"].map((d) => d.repeat(32)) as [string, string, string];
  const [a, again, b] = await Promise.all([desks.of(one), desks.of(one), desks.of(two)]);
  expect(a.desk).toBe(again.desk);
  await a.desk.setOrder("BUYS_MOST");
  expect((await b.desk.view()).shop.order).toBe("ASKED_FIRST");
  await desks.of(three);                                   // the third desk puts the longest unused one away
  await expect(b.desk.view()).resolves.toBeDefined();
  await expect(a.desk.view()).rejects.toThrow("cleared after a long pause");
  expect((await a.desk.nextDay()).ok).toBe(false);
  const yoga = api(desks, false);
  const ask = async (id: string | null, query: string) => (await yoga.fetch("http://desk/graphql", { method: "POST", headers: { "Content-Type": "application/json", ...(id ? { "X-Desk": id } : {}) }, body: JSON.stringify({ query }) })).json();
  const { data } = await ask(one, "mutation { nextDay { ok message desk { now order } } }");
  expect(data.nextDay).toEqual({ ok: false, message: expect.stringContaining("fresh one"), desk: { now: "2026-11-12T10:00:00.000Z", order: "ASKED_FIRST" } });
  for (const bad of [null, "x; DROP SCHEMA public"]) expect((await ask(bad, "{ desk { now } }")).errors[0].message).toContain("Reload the page");
  await desks.clear();
  expect((await pool.query("SELECT 1 FROM pg_namespace WHERE nspname LIKE 'callback\\_desk\\_%'")).rowCount).toBe(0);
});

test("reset pressed twice while the page reads the desk gives no error", async () => {
  await Promise.all([desk.reset(), desk.view(), desk.reset(), desk.view(), send(ava, "LINDEN-M"), desk.reset(), desk.view()]);
});

test("the hourly limit for AI texts is shared by all desks", async () => {
  let calls = 0;
  const desks = new Desks(pool, () => { calls++; return Promise.resolve({ text: "no", label: "test" }); });
  const [a, b] = [(await desks.of("a".repeat(32))).desk, (await desks.of("b".repeat(32))).desk];
  for (let i = 0; i < 30; i++) { await a.draft(ava, "LINDEN-M", true); await b.draft(ava, "LINDEN-M", true); }
  expect((await a.draft(ava, "LINDEN-M", true)).note).toContain("hourly limit");
  expect(calls).toBe(60);
  await desks.clear();
});

test("the GraphQL answer carries the outcome and the new desk together", async () => {
  const desks = new Desks(pool, null);
  const id = "a".repeat(32);
  await desks.of(id);
  const yoga = api(desks, false);
  const ask = async (query: string) => (await yoga.fetch("http://desk/graphql", { method: "POST", headers: { "Content-Type": "application/json", "X-Desk": id }, body: JSON.stringify({ query }) })).json();
  const { data } = await ask('mutation { setOrder(order: BUYS_MOST) { ok desk { order rows { group client { name } piece { sku } } } } }');
  expect(data.setOrder.desk.rows.find((r: { piece: { sku: string } }) => r.piece.sku === "LINDEN-M").client.name).toBe("Priya Nair");
  expect((await ask('{ draft(clientId: 99, sku: "LINDEN-M", useAi: false) { text } }')).errors[0].message).toContain("not in line");
  await desks.clear();
});
