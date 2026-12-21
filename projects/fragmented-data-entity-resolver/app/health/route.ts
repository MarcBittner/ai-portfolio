import { readFileSync } from "fs";
import { seeded } from "@/lib/seed";
import { VERSION } from "@/lib/service";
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
  let ready = false;
  let sessions = 0;
  try {
    ready = await Promise.race([seeded(), new Promise<boolean>((r) => setTimeout(() => r(false), 1500))]);
    if (ready) sessions = await visitorCount();
  } catch {
    ready = false;
  }
  return Response.json({ status: "ok", ok: true, version: VERSION, commit, data_ready: ready, backend: "supabase", sessions });
}
