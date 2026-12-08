import { analyze } from "@/lib/analyze";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  const text = typeof body?.text === "string" ? body.text.slice(0, 2000) : "";
  if (!text.trim()) return Response.json({ error: "text is required" }, { status: 400 });
  const visitor = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || "anonymous";
  return Response.json(await analyze(text, visitor, body?.useModel !== false));
}
