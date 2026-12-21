import { guard } from "@/lib/http";
import { platform } from "@/lib/state";
import { verifyEntries } from "@/lib/audit";

export const dynamic = "force-dynamic";

export function GET() {
  return guard(() => {
    const a = platform().audit;
    return { ...a.verify(), total: a.entries.length, entries: a.entries.slice(-25) };
  });
}

export function POST() {
  return guard(() => {
    const a = platform().audit;
    if (a.entries.length < 2) throw new Error("run the pipeline first");
    const target = a.entries[Math.max(0, a.entries.length - 2)];
    const copy = a.entries.map((e) => ({ ...e }));
    const i = copy.findIndex((e) => e.seq === target.seq);
    copy[i].detail = copy[i].detail + " (edited)";
    return { editedSeq: target.seq, ...verifyEntries(copy) };
  });
}
