import { settleWithinLimit } from "@/lib/engine";
import { answer, body, known } from "@/lib/http";
import { addCase, detail, readCase } from "@/lib/workspace";

export const dynamic = "force-dynamic";

export const POST = (req: Request) => answer(async () => {
  const n = readCase(await body(req));
  const ws = await known(req);
  const id = await addCase(ws, n);
  await settleWithinLimit(ws);
  return Response.json(await detail(ws, id), { status: 201 });
});
