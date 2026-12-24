import { brokenOffers, line, type Offer, type Shop } from "../src/server/turns";

const day = (d: number, h = 10) => new Date(Date.UTC(2026, 10, d, h));
const client = (id: number, name: string, extra = {}) => ({ id, name, spendCents: 0, textsOk: true, stoppedOn: null, lastText: null, lastTextStore: null, openReturn: null, ...extra });
const asked = (clientId: number, d: number, sku = "COAT") => ({ clientId, sku, kind: "ASKED" as const, since: day(d), why: `Asked on ${d} Nov` });
const taste = (clientId: number, sku = "COAT") => ({ clientId, sku, kind: "TASTE" as const, since: day(1), why: "Buys coats" });
const offer = (id: number, clientId: number, extra: Partial<Offer> = {}): Offer => ({ id, clientId, sku: "COAT", status: "HELD", until: day(13, 18), arrives: null, owesUpdate: false, ...extra });
const shop = (extra: Partial<Shop>): Shop => ({
  now: day(12), order: "ASKED_FIRST", clients: [client(1, "Ann A"), client(2, "Bo B"), client(3, "Cy C")],
  pieces: [{ sku: "COAT", name: "Coat", size: "M", priceCents: 100 }, { sku: "BOOT", name: "Boots", size: "38", priceCents: 200 }],
  wishes: [], purchases: [], offers: [], onHand: { COAT: 1, BOOT: 0 }, elsewhere: {}, ...extra,
});
const groups = (s: Shop) => line(s).map((r) => `${r.clientId}:${r.sku}:${r.group}`);

test("one piece goes to whoever asked first, and the next in line is told who is ahead", () => {
  const rows = line(shop({ wishes: [asked(2, 5), asked(1, 3)] }));
  expect(rows.map((r) => [r.clientId, r.group])).toEqual([[1, "NOW"], [2, "WAITS"]]);
  expect(rows[1]?.reason).toBe("Asked on 5 Nov. Next after Ann.");
});

test("the other turn order gives it to the client who buys most, but never ahead of someone who asked", () => {
  const clients = [client(1, "Ann A"), client(2, "Bo B", { spendCents: 500 }), client(3, "Cy C", { spendCents: 900 })];
  expect(groups(shop({ clients, order: "BUYS_MOST", wishes: [asked(1, 3), asked(2, 5), taste(3)] }))).toEqual(["2:COAT:NOW", "1:COAT:WAITS", "3:COAT:WAITS"]);
});

test("quiet days protect people who did not ask, and end on the seventh day", () => {
  const texted = (d: number) => [client(1, "Ann A", { lastText: day(d), lastTextStore: "Mill Road" })];
  expect(groups(shop({ clients: texted(9), wishes: [asked(1, 3)] }))).toEqual(["1:COAT:NOW"]);
  expect(line(shop({ clients: texted(9), wishes: [taste(1)] }))[0]?.reason).toBe("Mill Road texted on Mon 9 Nov, and this client did not ask for the piece. Wait until Mon 16 Nov.");
  expect(groups(shop({ clients: texted(5), wishes: [taste(1)] }))).toEqual(["1:COAT:NOW"]);
});

test("STOP, a purchase, an open return and an earlier no each keep a client out of the line", () => {
  const cases: [Partial<Shop>, RegExp][] = [
    [{ clients: [client(1, "Ann A", { textsOk: false, stoppedOn: day(1) })] }, /Replied STOP on Sun 1 Nov/],
    [{ purchases: [{ clientId: 1, sku: "COAT", at: day(10), place: "online" }] }, /Bought it online on Tue 10 Nov/],
    [{ clients: [client(1, "Ann A", { openReturn: "torn seam" })] }, /open return: torn seam/],
    [{ offers: [offer(1, 1, { status: "NO" })] }, /said no/],
    [{ offers: [offer(1, 1, { status: "LAPSED" })] }, /did not answer/],
  ];
  for (const [extra, reason] of cases) {
    const rows = line(shop({ wishes: [asked(1, 3)], ...extra }));
    expect(rows.map((r) => r.group)).toEqual(["NOT_NOW"]);
    expect(rows[0]?.reason).toMatch(reason);
  }
  // Bought before they asked again: they want a second one.
  expect(groups(shop({ wishes: [asked(1, 3)], purchases: [{ clientId: 1, sku: "COAT", at: day(1), place: "online" }] }))).toEqual(["1:COAT:NOW"]);
});

test("a client in two lines gets one offer at a time, and the other piece goes on to the next", () => {
  expect(groups(shop({ onHand: { COAT: 1, BOOT: 1 }, wishes: [asked(1, 3), asked(1, 4, "BOOT"), asked(2, 5, "BOOT")] })))
    .toEqual(["1:COAT:NOW", "2:BOOT:NOW", "1:BOOT:WAITS"]);
});

test("a promised piece is not offered twice", () => {
  expect(groups(shop({ wishes: [asked(1, 3), asked(2, 5)], offers: [offer(1, 1)] }))).toEqual(["1:COAT:HELD", "2:COAT:WAITS"]);
});

test("when a promised piece is sold the newest promise breaks first, and a yes outranks silence", () => {
  const offers = [offer(1, 1), offer(2, 2), offer(3, 3, { status: "YES" })];
  expect([...brokenOffers(shop({ onHand: { COAT: 3 }, offers }))]).toEqual([]);
  expect([...brokenOffers(shop({ onHand: { COAT: 2 }, offers }))]).toEqual([2]);
  expect([...brokenOffers(shop({ onHand: { COAT: -1 }, offers }))]).toEqual([3, 1, 2]);
});

test("a broken promise leaves nothing free for the people behind it", () => {
  expect(groups(shop({ onHand: { COAT: 0 }, wishes: [asked(1, 3), asked(2, 5)], offers: [offer(1, 1)] }))).toEqual(["1:COAT:BROKEN", "2:COAT:WAITS"]);
});
