import { computeQuote, validateQuoteInput } from "@/lib/quote";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const checked = validateQuoteInput(body.input ?? body);
  if (!checked.input) return Response.json({ error: "validation_failed", errors: checked.errors }, { status: 400, headers: NO_STORE });
  return Response.json({ quote: computeQuote(checked.input) }, { headers: NO_STORE });
}
