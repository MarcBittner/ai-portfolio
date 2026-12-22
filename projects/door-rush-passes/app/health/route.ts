import { db } from "../../lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  const { pool } = await db();
  await pool.query("SELECT 1");
  return Response.json({ ok: true });
}
