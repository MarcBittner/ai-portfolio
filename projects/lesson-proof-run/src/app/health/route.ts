import { db } from "@/server/http.ts";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    await db().query("select 1");
    return Response.json({ ok: true });
  } catch {
    return Response.json({ ok: false, error: "The database does not answer." }, { status: 500 });
  }
}
