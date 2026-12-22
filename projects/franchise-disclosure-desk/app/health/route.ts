import { asOperator } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  const [row] = await asOperator<{ brands: number }>("select count(*)::int as brands from app.brands");
  return Response.json({ status: "ok", brands: row.brands });
}
