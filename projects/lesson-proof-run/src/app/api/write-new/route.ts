import { jsonBody, route } from "@/server/http.ts";
import { choicesForNew, gateway, writeNew } from "@/server/model.ts";

export const dynamic = "force-dynamic";
export const GET = route(async () => ({ on: gateway() !== "", ...choicesForNew() }));
export const POST = route(async (req: Request) => {
  const b = await jsonBody(req);
  return writeNew(String(b.skill), Number(b.grade), String(b.theme), String(b.visitor ?? "").replace(/[^a-z0-9-]/gi, "").slice(0, 64));
});
