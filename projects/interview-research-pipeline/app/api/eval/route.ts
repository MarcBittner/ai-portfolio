import { evaluate } from "@/lib/eval";
import { ALL_CHECKS } from "@/lib/grade";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const breakIt = new URL(req.url).searchParams.get("break") === "staleness";
  return Response.json(evaluate(breakIt ? { ...ALL_CHECKS, staleness: false } : ALL_CHECKS));
}
