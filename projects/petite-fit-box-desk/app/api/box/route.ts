import { buildBox } from "@/lib/fit";
import { readNote } from "@/lib/llm";
import { parseWithRules } from "@/lib/rules";
import { body, parseRequest } from "@/lib/request";

export async function POST(req: Request) {
  const b = await body(req);
  const { who, notes } = parseRequest(b);
  if (!who) return Response.json({ error: "unknown customer" }, { status: 404 });
  const visitor = req.headers.get("x-forwarded-for")?.split(",")[0] ?? "anon";
  // Only the newest note goes to the model; earlier ones keep the reading the visitor already saw.
  const earlier = notes.slice(0, -1).flatMap(parseWithRules);
  const latest = notes.at(-1);
  const reading = latest ? await readNote(latest, b.useModel === true, visitor) : null;
  const signals = [...earlier, ...(reading?.signals ?? [])];
  return Response.json({ ...buildBox(who, signals), signals, reading });
}
