import { settleWithinLimit } from "@/lib/engine";
import { answer, body, cookieFor, visitor } from "@/lib/http";
import { addCase, detail, readCase } from "@/lib/workspace";

export const dynamic = "force-dynamic";

export const POST = (req: Request) => answer(async () => {
  const n = readCase(await body(req));
  // A new case needs nothing from before, so what the reader typed survives a restart of the server.
  const { ws, fresh } = await visitor(req);
  const id = await addCase(ws, n);
  await settleWithinLimit(ws);
  return Response.json(await detail(ws, id), { status: 201, headers: fresh ? { "Set-Cookie": cookieFor(req, ws) } : undefined });
});
