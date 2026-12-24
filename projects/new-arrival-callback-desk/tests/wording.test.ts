import { check, houseText, write, type Facts } from "../src/server/wording";

const pieces = [
  { sku: "LINDEN-M", name: "Linden wool coat", size: "M", priceCents: 42000 }, { sku: "FENNEL-S", name: "Fennel cardigan", size: "S", priceCents: 14500 },
];
const facts = (extra: Partial<Facts> = {}): Facts => ({
  purpose: "OFFER", piece: pieces[0]!, catalogue: pieces, onHand: 1, store: "Harbor Street", asked: true,
  client: { id: 1, name: "Ava Lindgren", spendCents: 0, textsOk: true, stoppedOn: null, lastText: null, lastTextStore: null, openReturn: null },
  now: new Date("2026-11-12T10:00:00Z"), until: new Date("2026-11-13T18:00:00Z"), arrives: null, ...extra,
});
const quotes = (text: string, extra: Partial<Facts> = {}) => check(text, facts(extra)).map((f) => f.quote);

test("the house wording passes its own check for every purpose", () => {
  const arrives = new Date("2026-11-14T10:00:00Z");
  for (const f of [facts(), facts({ asked: false }), facts({ purpose: "UPDATE", arrives, until: new Date("2026-11-16T18:00:00Z") }), facts({ purpose: "SORRY", onHand: 0 })])
    expect(check(houseText(f), f)).toEqual([]);
});

test.each([
  ["Hi Marcus, the coat is here.", ["Marcus"]],
  ["Hi Ava, it is $380.", ["$380"]],
  ["Hi Ava, it is $420.00, yours for 420 dollars.", []],
  ["Hi Ava, 20% off today!", ["20% off"]],
  ["Hi Ava, with free shipping.", ["free shipping"]],
  ["Hi Ava, feel free to stop by.", []],
  ["Hi Ava, size L is here.", ["size L"]],
  ["Hi Ava, it came in a medium.", []],
  ["Hi Ava, only two left!", ["only two left"]],
  ["Hi Ava, it is our last one.", []],
  ["Hi Ava, the Fennel would suit you too.", ["Fennel"]],
  ["Hi Ava, I can hold it until Sunday.", ["Sunday"]],
  ["Hi Ava, I can hold it until Friday.", []],
  ["Hi Ava, it is half off.", ["half off"]],
  ["Hi Ava, I can hold it until tomorrow.", []],
  ["Hi Ava, I can hold it until next week.", ["next week"]],
  ["Hi Ava, I can hold it until 20 November.", ["20 November"]],
  ["Hi Ava, I can hold it until Nov 13.", []],
  ["Hi Ava, yours for 380 bucks.", ["380 bucks"]],
  ["Hi Ava, I sat down and thought of you.", []],
  ["Hi Ava, I noticed you were browsing coats.", ["noticed you were browsing"]],
])("%s", (text, expected) => expect(quotes(text)).toEqual(expected));

test("stock words are checked against the pieces in the store", () => {
  expect(quotes("Hi Ava, it is our last one.", { onHand: 3 })).toEqual(["our last one"]);
  expect(quotes("Hi Ava, three left.", { onHand: 3 })).toEqual([]);
});

test("an apology may not promise a hold, and no text may be empty or too long", () => {
  expect(quotes("Hi Ava, sorry, I will hold one until Friday.", { purpose: "SORRY", onHand: 0 })).toEqual(["Friday", "hold one"]);
  expect(check("  ", facts())).toHaveLength(1);
  expect(quotes("a".repeat(321))).toEqual(["321 characters"]);
});

const model = (text: string) => () => Promise.resolve({ text, label: "test model" });

test("a model text is used only when nothing in it is unsupported or missing", async () => {
  const good = await write(facts(), model("Hi Ava, your coat in size M is here, $420. Shall I hold it until Friday?"));
  expect(good.writer).toBe("Written by AI (test model)");
  const offer = await write(facts(), model("Hi Ava, your coat is here with 10% off. Shall I hold it until Friday?"));
  expect(offer).toMatchObject({ text: houseText(facts()), writer: "House wording" });
  expect(offer.note).toContain('it said "10% off"');
  expect((await write(facts(), model("Hi Ava, your coat is here!"))).note).toContain("the day the hold ends");
});

test("without a model, or when it fails, the reader gets the house wording and is told why", async () => {
  expect((await write(facts(), null)).note).toMatch(/No AI model is connected/);
  const down = await write(facts(), () => Promise.reject(new Error("down")));
  expect(down).toMatchObject({ text: houseText(facts()), note: "The AI model did not answer, so this is the store's standard text." });
});
