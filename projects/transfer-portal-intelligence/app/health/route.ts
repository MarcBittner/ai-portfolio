import { readFileSync } from "fs";
import { getCtx } from "@/lib/db";
import { visitorCount } from "@/lib/state";

export const dynamic = "force-dynamic";

export async function GET() {
  let commit = process.env.COMMIT ?? "";
  if (!commit) {
    try {
      commit = readFileSync("commit.txt", "utf8").trim();
    } catch {
      commit = "dev";
    }
  }
  let ready: number | null = null;
  let sessions = 0;
  try {
    const c = await Promise.race([getCtx(), new Promise<null>((r) => setTimeout(() => r(null), 1500))]);
    if (c) {
      ready = c.ready;
      sessions = await visitorCount();
    }
  } catch {
    ready = null;
  }
  return Response.json({ ok: true, commit, data_ready: ready !== null, seed_ms: ready, sessions });
}
