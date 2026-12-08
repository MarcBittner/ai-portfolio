import { runEval } from "@/lib/eval";

export const GET = () => Response.json(runEval());
