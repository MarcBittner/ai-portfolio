import { runEval } from "@/lib/eval";

export function GET() {
  return Response.json(runEval());
}
