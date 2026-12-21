import { guard } from "@/lib/http";
import { platform } from "@/lib/state";
import { spotCheck } from "@/lib/llm";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(async () => {
    const run = platform().run;
    if (!run || !run.clean.size) throw new Error("run the pipeline first");
    const notes = [...run.clean.values()].filter((r) => r.note.includes("[")).slice(0, 3).map((r) => r.note);
    const visitor = (req.headers.get("x-forwarded-for") ?? "demo").split(",")[0].trim();
    const res = await spotCheck(notes, visitor);
    platform().audit.add("model", "spotcheck", Array.isArray(res) ? `${res.length} scrubbed notes checked` : res.unavailable);
    return res;
  });
}
