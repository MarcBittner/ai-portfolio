import { sharedStore } from "@/lib/db";
import { workspaces } from "@/lib/schema";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const store = await sharedStore();
    await store.db.select().from(workspaces).limit(1);
    return Response.json({ ok: true, service: "creator-publishing-core" });
  } catch (error) {
    return Response.json(
      { ok: false, error: error instanceof Error ? error.message : "unavailable" },
      { status: 500 },
    );
  }
}
