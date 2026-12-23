import { sampleEntries } from "@/lib/content";
import { checkRelease, parseRelease } from "@/lib/release";

export async function POST(request: Request) {
  const release = parseRelease(await request.json().catch(() => null));
  if (!release) return Response.json({ error: "Send { changes: [], adapters: [] } with known change ids" }, { status: 422 });
  return Response.json(checkRelease(sampleEntries, release));
}
