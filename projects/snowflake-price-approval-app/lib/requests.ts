import { sqlFile, type Row, type Warehouse } from "./warehouse";

export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export const REASONS = ["Competitive tender", "Volume order", "Renewal at risk", "New account", "Framework agreement"];

const NUMERIC = ["quantity", "discount_pct", "list_price", "unit_cost", "net_price", "net_value", "discount_value", "margin_pct", "rep_limit_pct", "manager_limit_pct", "floor_margin_pct"];

// Both drivers return DECIMAL as text or number; the screen wants numbers.
const typed = (row: Row): Row =>
  Object.fromEntries(Object.entries(row).map(([k, v]) => [k, NUMERIC.includes(k) && v !== null ? Number(v) : v]));

export async function findUser(db: Warehouse, username: string) {
  const [user] = await db.query("SELECT * FROM app_user WHERE UPPER(username) = UPPER(?)", [username]);
  if (!user) throw new Refused("Your user has no access to this app.", 403);
  return user;
}

export async function listRequests(db: Warehouse, username: string) {
  const rows = await db.query(
    `SELECT * FROM v_request_access WHERE username = ?
     ORDER BY CASE WHEN status = 'open' THEN 0 ELSE 1 END, discount_value DESC`,
    [username],
  );
  return rows.map(typed);
}

export async function catalog(db: Warehouse, region: string | null) {
  const products = await db.query("SELECT sku, name, list_price FROM product ORDER BY sku");
  const accounts = await db.query(
    "SELECT DISTINCT account, region FROM price_request WHERE ? IS NULL OR region = ? ORDER BY account",
    [region, region],
  );
  return { products: products.map(typed), accounts, reasons: REASONS };
}

export async function decide(db: Warehouse, username: string, id: string, decision: unknown) {
  if (decision !== "approved" && decision !== "rejected") throw new Refused("Decision must be approved or rejected.", 422);
  const changed = await db.run(sqlFile("decide.sql"), [decision, username, id, username]);
  if (changed === 1) return;
  const [row] = await db.query("SELECT blocked_reason FROM v_request_access WHERE username = ? AND request_id = ?", [username, id]);
  if (!row) throw new Refused("No such request in your region.", 404);
  throw new Refused(String(row.blocked_reason || "The request changed. Reload it."), 409);
}

export async function raise(db: Warehouse, username: string, input: Record<string, unknown>) {
  const { account, sku, quantity, discount_pct, reason } = input;
  const whole = (n: unknown) => typeof n === "number" && Number.isInteger(n) && n >= 1 && n <= 10000;
  if (!whole(quantity)) throw new Refused("Quantity must be a whole number from 1 to 10000.", 422);
  if (typeof discount_pct !== "number" || !(discount_pct >= 0 && discount_pct <= 60)) throw new Refused("Discount must be from 0 to 60 percent.", 422);
  if (typeof reason !== "string" || !REASONS.includes(reason)) throw new Refused("Choose a reason from the list.", 422);
  const [known] = await db.query("SELECT DISTINCT region FROM price_request WHERE account = ?", [String(account)]);
  if (!known) throw new Refused("Choose an account from the list.", 422);
  const [{ total }] = await db.query("SELECT COUNT(*) AS total FROM price_request");
  if (Number(total) >= 200) throw new Refused("The demo is full. Press Reset sample data.", 409);
  const region = String(known.region);
  const changed = await db.run(sqlFile("raise.sql"), [region, String(account), quantity as number, discount_pct, reason, username, region, String(sku)]);
  if (changed !== 1) throw new Refused("That product or account is not open to you.", 403);
}
