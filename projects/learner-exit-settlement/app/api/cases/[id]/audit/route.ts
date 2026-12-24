import { auditText } from "@/lib/audit";
import { answer, caseId, known } from "@/lib/http";
import { detail } from "@/lib/workspace";

export const dynamic = "force-dynamic";

export const GET = (req: Request, { params }: { params: Promise<{ id: string }> }) => answer(async () => {
  const id = caseId((await params).id);
  return new Response(auditText(await detail(await known(req), id)), {
    headers: { "Content-Type": "text/plain; charset=utf-8", "Content-Disposition": `attachment; filename="${id}-settlement.txt"` },
  });
});
