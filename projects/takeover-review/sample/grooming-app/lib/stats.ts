import { sql } from "./db";

export async function countOpenInvoices(salonId: string): Promise<number> {
  const [row] = await sql`select count(*)::int as open from invoices where salon_id = ${salonId} and status = 'open'`;
  return row.open;
}
