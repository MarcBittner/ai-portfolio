import { guard, jsonBody } from "@/lib/http";
import { platform, snapshot } from "@/lib/state";
import { grant, rawLayer, readRows } from "@/lib/access";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const u = new URL(req.url);
    const role = u.searchParams.get("role") ?? "";
    const who = u.searchParams.get("who") ?? "anonymous";
    if (u.searchParams.get("layer") === "raw") rawLayer(platform(), who);
    return readRows(platform(), role, who, u.searchParams.get("category"), Number(u.searchParams.get("limit")) || 8, u.searchParams.get("visitor") ?? "");
  });
}

export function POST(req: Request) {
  return guard(async () => {
    const b = await jsonBody(req);
    grant(platform(), String(b.role ?? ""), String(b.who ?? "anonymous"), String(b.visitor ?? ""));
    return snapshot(platform());
  });
}
