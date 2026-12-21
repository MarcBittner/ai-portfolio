import { guard, jsonBody } from "@/lib/http";
import { platform, snapshot } from "@/lib/state";
import { ALL_DETECTORS, type Detector } from "@/lib/deid";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(async () => {
    const b = await jsonBody(req);
    const p = platform();
    const action = String(b.action ?? "start");
    if (action === "start") {
      const off = Array.isArray(b.disabled) ? (b.disabled as string[]).filter((d): d is Detector => (ALL_DETECTORS as string[]).includes(d)) : [];
      p.start(Number(b.rows) || 60000, off);
      p.process(typeof b.crashAfter === "number" ? b.crashAfter : undefined);
    } else if (action === "resume") {
      if (!p.run || p.run.status !== "failed") throw new Error("nothing to resume");
      p.audit.add("pipeline", "run.resume", `run ${p.run.id}: resuming at chunk ${p.run.committed.length}`);
      p.process();
    } else if (action === "release") {
      p.release();
    }
    return snapshot(p);
  });
}
