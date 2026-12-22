import { record, type Scan } from "../../../lib/door";
import { bad, body, nightId } from "../../../lib/http";
import { openNight } from "../../../lib/sales";

export async function POST(req: Request) {
  const b = await body(req);
  const night = nightId(b.night);
  const scans = Array.isArray(b.scans) ? (b.scans as Scan[]) : [];
  const ok = scans.every(
    (s) => typeof s?.token === "string" && typeof s.door === "string" && s.door.length < 30 && !Number.isNaN(Date.parse(s.scannedAt)),
  );
  if (!night || !scans.length || scans.length > 50 || !ok) return bad("night and scans");
  await openNight(night, 200);
  return Response.json(await record(night, scans));
}
