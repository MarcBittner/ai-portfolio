import assert from "node:assert/strict";
import { test } from "node:test";
import { dedupe, mapRecord, normaliseMake, splitTitle } from "../src/canon";
import { BASELINE_MAPPING, baselineRecords } from "../src/data";
import { parseNum } from "../src/feed";
import { Listing } from "../src/types";

test("parseNum reads US, European and symbol formats", () => {
  assert.equal(parseNum("$1,950,000"), 1950000);
  assert.equal(parseNum("41.500,00 €"), 41500);
  assert.equal(parseNum("12,5"), 12.5);
  assert.equal(parseNum("n/a"), null);
  assert.equal(parseNum(48200), 48200);
});

test("title splitting handles multiword makes and aliases", () => {
  assert.deepEqual(splitTitle("1964 Aston Martin DB5 Saloon"), { year: 1964, make: "Aston Martin", model: "DB5", trim: "Saloon" });
  assert.deepEqual(splitTitle("1956 Mercedes-Benz 300SL Gullwing"), { year: 1956, make: "Mercedes-Benz", model: "300SL", trim: "Gullwing" });
  assert.equal(splitTitle("Porsche 911"), null);
  assert.equal(normaliseMake("Chevy"), "Chevrolet");
});

test("baseline feeds map cleanly, with trim and chassis optional", () => {
  for (const feed of ["auction-house-a", "dealer-b", "venue-c"] as const) {
    for (const r of baselineRecords(feed)) {
      const out = mapRecord(feed, r, BASELINE_MAPPING[feed]);
      assert.deepEqual(out.reasons, [], `${feed} ${JSON.stringify(r)}`);
    }
  }
});

test("currency transform converts the venue price to dollars", () => {
  const r = baselineRecords("venue-c")[0];
  const out = mapRecord("venue-c", r, BASELINE_MAPPING["venue-c"]);
  assert.ok(Math.abs(out.listing!.price_usd - 112500 * 0.98) / 112500 < 0.03);
});

const L = (o: Partial<Listing>): Listing => ({
  feed: "auction-house-a", lot_id: "x", chassis_id: "", year: 1969, make: "Ford", model: "Mustang", trim: "",
  price_usd: 400000, mileage_mi: 31800, location: "", url: "https://x.example/1", ...o,
});

test("dedupe merges on chassis and fuzzily when one side has no chassis", () => {
  const merged = dedupe([
    L({ feed: "auction-house-a", chassis_id: "9F02R1234" }),
    L({ feed: "dealer-b", chassis_id: "", price_usd: 420000, mileage_mi: 31800 }),
    L({ feed: "venue-c", chassis_id: "9F02R1234", price_usd: 395000 }),
    L({ feed: "venue-c", chassis_id: "ZZ99", year: 1970, lot_id: "y" }),
  ]);
  assert.equal(merged.length, 2);
  assert.equal(merged[0].sources.length, 3);
  assert.equal(merged[0].merged_by, "fuzzy");
});

test("dedupe does not merge different mileage or two lots from one feed", () => {
  const merged = dedupe([
    L({ chassis_id: "" }),
    L({ feed: "dealer-b", chassis_id: "", mileage_mi: 52000 }),
    L({ chassis_id: "", lot_id: "z" }),
  ]);
  assert.equal(merged.length, 3);
});
