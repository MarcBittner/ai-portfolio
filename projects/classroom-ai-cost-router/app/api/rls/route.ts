import { DISTRICTS, isolationReport, SCHEMA } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const asked = new URL(req.url).searchParams.get("district");
  const district = DISTRICTS.find((d) => d === asked) ?? DISTRICTS[0];
  return Response.json({ district, districts: DISTRICTS, schema: SCHEMA.trim(), ...(await isolationReport(district)) });
}
