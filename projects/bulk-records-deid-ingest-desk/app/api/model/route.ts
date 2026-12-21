import { guard } from "@/lib/http";
import { platform } from "@/lib/state";
import { DDL, MIGRATION, indexVsScan } from "@/lib/model";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const run = platform().run;
    const u = new URL(req.url);
    const category = u.searchParams.get("category") ?? "billing";
    const min = Number(u.searchParams.get("min") ?? 900);
    return { ddl: DDL, migration: MIGRATION, timing: run && run.clean.size ? indexVsScan([...run.clean.values()], category, min) : null };
  });
}
