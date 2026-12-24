import { PING, warehouse } from "@/lib/warehouse";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const db = await warehouse();
    await db.query(PING);
    return Response.json({ status: "ok", warehouse: db.kind });
  } catch (error) {
    console.error(error);
    return Response.json({ status: "warehouse unavailable" }, { status: 503 });
  }
}
