import { tx } from "./db";
import { post } from "./ledger";

export const SHOPPER = "sam";

const BRANDS: [string, string][] = [["fernway", "Fernway Goods"], ["cedar", "Salt & Cedar"], ["loop", "Loopstitch"]];

const VARIANTS: [string, string, string, string, number, number, string][] = [
  ["TOTE-SAND", "fernway", "Canvas tote", "Sand", 3400, 6, "tote-sand"],
  ["TOTE-OLIVE", "fernway", "Canvas tote", "Olive", 3400, 1, "tote-olive"],
  ["MUG-SPECK", "cedar", "Stoneware mug", "Speckle", 2200, 9, "mug-speckle"],
  ["CNDL-CEDAR", "cedar", "Soy candle", "Cedar", 1850, 4, "candle-cedar"],
  ["CNDL-FIG", "cedar", "Soy candle", "Fig", 1850, 7, "candle-fig"],
  ["BEANIE-RUST", "loop", "Wool beanie", "Rust", 2800, 5, "beanie-rust"],
];

export async function seed(): Promise<void> {
  await tx(async (c) => {
    await c.query(
      "TRUNCATE brands, variants, brand_updates, shoppers, orders, order_lines, refunds, accounts, ledger_txns, ledger_postings, processor_charges, processor_refunds RESTART IDENTITY CASCADE",
    );
    for (const b of BRANDS) {
      await c.query("INSERT INTO brands VALUES ($1,$2)", b);
      await c.query("INSERT INTO accounts (id,label) VALUES ($1,$2)", [`brand:${b[0]}`, `Owed to ${b[1]}`]);
    }
    for (const v of VARIANTS) {
      await c.query("INSERT INTO variants VALUES ($1,$2,$3,$4,$5,$6,$7,1)", v);
    }
    await c.query("INSERT INTO shoppers VALUES ($1,'Sam')", [SHOPPER]);
    await c.query("INSERT INTO accounts (id,label) VALUES ($1,'Sam''s store credit'), ('hold','Credit held for open orders')", [`credit:${SHOPPER}`]);
    await c.query(
      "INSERT INTO accounts (id,label,may_go_negative) VALUES ('card','Card money received (negative)',true), ('promo','Rewards paid by the shop (negative)',true)",
    );
    await post(c, null, "welcome credit", [["promo", -1000], [`credit:${SHOPPER}`, 1000]]);
  });
}
