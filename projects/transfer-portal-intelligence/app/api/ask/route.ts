import { answer } from "@/lib/ask";
import { filtersFromParams } from "@/lib/queries";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid, day } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const { filters } = filtersFromParams(Object.fromEntries(new URLSearchParams(String(b.filters ?? "").slice(0, 1000))));
  const a = await answer(String(b.question ?? ""), filters, vid, day);
  return a ? Response.json(a) : Response.json({ error: "No written answer right now. The filters and results below still apply." }, { status: 503 });
}
