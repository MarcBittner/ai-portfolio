import { approve, Refusal, spend, takeOver, work, type Ended } from "@/lib/engine";
import { answer, body, caseId, known } from "@/lib/http";
import type { Cover } from "@/lib/plan";
import { detail } from "@/lib/workspace";

export const dynamic = "force-dynamic";
type Ctx = { params: Promise<{ id: string }> };
const COVERS: unknown[] = ["program", "after_notice", "after_leaving"];

export const GET = (req: Request, { params }: Ctx) => answer(async () => {
  const id = caseId((await params).id);
  return Response.json(await detail(await known(req), id));
});

export const POST = (req: Request, { params }: Ctx) => answer(async () => {
  const id = caseId((await params).id);
  const b = await body(req);
  const ws = await known(req);
  let ended: Ended | null = null;
  if (b.action === "approve") {
    if (!Number.isInteger(b.version)) throw new Refusal("The approval does not say which version of the case it is for.", 422);
    const cover = b.cover == null ? null : COVERS.includes(b.cover) ? (b.cover as Cover) : undefined;
    if (cover === undefined) throw new Refusal("Choose who covers the gap first.", 422);
    const note = typeof b.note === "string" ? b.note : "";
    if (note.length > 500) throw new Refusal("Keep the reason under 500 characters.", 422);
    ended = await work(ws, id, await approve(ws, id, { version: b.version as number, cover, note, who: "You" }), b.cut === true);
  } else if (b.action === "resume") ended = await work(ws, id, await takeOver(ws, id));
  else if (b.action === "spend") await spend(ws, id, 2_500);
  else throw new Refusal("Unknown action.", 422);
  return Response.json({ ...(await detail(ws, id)), ended });
});
