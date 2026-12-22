import { db } from "../../../lib/db";
import { bad, body, nightId } from "../../../lib/http";
import { openNight } from "../../../lib/sales";

export async function POST(req: Request) {
  const night = nightId((await body(req)).night);
  if (!night) return bad("night");
  await openNight(night, 200);
  const { pool, keys } = await db();
  const { rows } = await pool.query("SELECT capacity, sold FROM night WHERE id = $1", [night]);
  return Response.json({ ...rows[0], publicKey: keys.publicKey });
}
