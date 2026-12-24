import { answer } from "@/lib/ask";
import { filtersFromParams } from "@/lib/queries";
import { viewFrom } from "@/lib/view";

const NONE = { error: "No written answer right now. The filters and results below still apply." };

// One JSON object per line: {"partial": text} while the summary is being written, then the checked answer or an error.
export async function POST(req: Request) {
  const { vid, day } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const { filters } = filtersFromParams(Object.fromEntries(new URLSearchParams(String(b?.filters ?? "").slice(0, 1000))));
  const enc = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    async start(out) {
      const send = (line: object) => {
        try {
          out.enqueue(enc.encode(JSON.stringify(line) + "\n"));
        } catch {} // the visitor left; the answer is still finished and cached
      };
      let last = "";
      const partial = (text: string) => {
        if (text !== last) send({ partial: (last = text) });
      };
      try {
        send((await answer(String(b?.question ?? ""), filters, vid, day, partial)) ?? NONE);
      } catch (e) {
        console.error("ask", e instanceof Error ? e.message : e);
        send(NONE);
      }
      try {
        out.close();
      } catch {}
    },
  });
  // no-transform: compression would hold the lines back until the end.
  return new Response(body, { headers: { "content-type": "application/x-ndjson", "cache-control": "no-store, no-transform", "x-accel-buffering": "no" } });
}
