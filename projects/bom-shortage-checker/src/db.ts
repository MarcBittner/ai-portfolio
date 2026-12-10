import knex, { Knex } from "knex";
import { OFFERS, PARTS, Offer, Part } from "./catalog";

export function connect(): Knex {
  return knex({ client: "pg", connection: process.env.DATABASE_URL, pool: { min: 0, max: 5 } });
}

export async function migrate(db: Knex): Promise<void> {
  if (await db.schema.hasTable("parts")) return;
  await db.schema
    .createTable("parts", (t) => {
      t.text("id").primary();
      t.text("mpn").notNullable().unique();
      t.text("maker").notNullable();
      t.text("category").notNullable();
      t.text("pkg").notNullable();
      t.double("value");
      t.double("voltage");
      t.double("tolerance");
      t.text("pinout");
      t.text("lifecycle").notNullable();
      t.text("description").notNullable();
    })
    .createTable("offers", (t) => {
      t.text("sku").primary();
      t.text("part_id").notNullable().references("parts.id");
      t.text("supplier").notNullable();
      t.integer("stock").notNullable().checkPositive("stock_positive");
      t.double("price").notNullable();
      t.integer("restock_days").notNullable();
    })
    .createTable("substitutions", (t) => {
      t.text("session").notNullable();
      t.text("part_id").notNullable().references("parts.id");
      t.text("substitute_id").notNullable().references("parts.id");
      t.text("approved_by").notNullable();
      t.timestamp("approved_at").notNullable().defaultTo(db.fn.now());
      t.primary(["session", "part_id"]);
    })
    .createTable("outbox", (t) => {
      t.increments("id");
      t.text("session").notNullable().index();
      t.text("topic").notNullable();
      t.jsonb("payload").notNullable();
      t.timestamp("created_at").notNullable().defaultTo(db.fn.now());
    });
  await db("parts").insert(PARTS);
  await db("offers").insert(OFFERS.map((o) => ({
    sku: o.sku, part_id: o.partId, supplier: o.supplier, stock: o.stock, price: o.price, restock_days: o.restockDays,
  })));
}

export const loadParts = (db: Knex): Promise<Part[]> => db<Part>("parts").select("*");

export const loadOffers = (db: Knex): Promise<Offer[]> =>
  db("offers").select({ partId: "part_id", supplier: "supplier", sku: "sku", stock: "stock", price: "price", restockDays: "restock_days" });
