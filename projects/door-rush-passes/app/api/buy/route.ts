import { bad, body, nightId } from "../../../lib/http";
import { buy, openNight } from "../../../lib/sales";

export async function POST(req: Request) {
  const b = await body(req);
  const night = nightId(b.night);
  if (!night || typeof b.key !== "string" || !b.key || b.key.length > 64) return bad("night and key");
  await openNight(night, 200);
  return Response.json(await buy(night, b.key, "You"));
}
