import { Refusal, settleWithinLimit } from "@/lib/engine";
import { answer, body, cookieFor, known, visitor } from "@/lib/http";
import { createWorkspace, list, setLimit } from "@/lib/workspace";

export const dynamic = "force-dynamic";

export const GET = (req: Request) => answer(async () => {
  const { ws, fresh } = await visitor(req);
  return Response.json(await list(ws), fresh ? { headers: { "Set-Cookie": cookieFor(req, ws) } } : undefined);
});

export const POST = (req: Request) => answer(async () => {
  const b = await body(req);
  if (b.action === "reset") {
    const old = await visitor(req);
    const ws = old.fresh ? old.ws : await createWorkspace(old.ws);
    return Response.json(await list(ws), { headers: { "Set-Cookie": cookieFor(req, ws) } });
  }
  const ws = await known(req);
  if (b.action !== "limit") throw new Refusal("Unknown action.", 422);
  const text = String(b.dollars ?? "").trim().replace(/^\$/, "");
  if (!/^\d{1,4}(\.\d{1,2})?$/.test(text)) throw new Refusal("The limit must be an amount from 0 to 9999.99.", 422);
  await setLimit(ws, Math.round(Number(text) * 100));
  const settled = await settleWithinLimit(ws);
  return Response.json({ ...(await list(ws)), settled });
});
