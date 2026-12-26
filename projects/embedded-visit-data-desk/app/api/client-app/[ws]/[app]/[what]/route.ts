import { takeMessage, tellHeld } from "@/lib/receiver";

export async function POST(req: Request, { params }: { params: Promise<{ ws: string; app: string; what: string }> }) {
  const { ws, app, what } = await params;
  if (what === "inbox") return takeMessage(req, ws, app);
  if (what === "held") return tellHeld(req, ws, app);
  return Response.json({ error: "Not found." }, { status: 404 });
}
