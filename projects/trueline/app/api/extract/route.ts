import { NextResponse } from "next/server";
import { extractLineItems } from "@/convex/lib/llm";
import { DEMO_CATALOG, DEMO_PO_LINES } from "@/convex/lib/demoData";
import { reconcileLine } from "@/convex/lib/reconcile";

export const dynamic = "force-dynamic";

const MAX_CHARS = 4000;

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  const rawText = typeof body?.rawText === "string" ? body.rawText.slice(0, MAX_CHARS) : "";
  if (!rawText.trim()) return NextResponse.json({ error: "rawText is required" }, { status: 400 });
  const t0 = Date.now();
  const { lines, provider, model } = await extractLineItems(rawText, { mode: "auto" });
  const reconciled = lines.map((l) => ({ ...l, ...reconcileLine(l, DEMO_PO_LINES, DEMO_CATALOG) }));
  return NextResponse.json({ provider, model, latencyMs: Date.now() - t0, lines: reconciled });
}
