import { parseScenario, runPipeline } from "@/lib/queue";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  return Response.json(await runPipeline(parseScenario(body)));
}
