import { guard, hdr } from "@/lib/http";
import { HttpError, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const url = new URL(req.url);
    const q = (url.searchParams.get("q") ?? "").trim();
    if (q.length < 2 || q.length > 200) throw new HttpError(422, "query must be 2 to 200 characters");
    const type = url.searchParams.get("type");
    const { xTenant, xSession } = hdr(req);
    const { index } = tenantIndex(xTenant, xSession);
    const hits = index.search(q, type ? [type] : null, 6).map((h) => ({
      doc: h.chunk.doc,
      doc_title: index.docs.get(h.chunk.doc)!.title,
      type: h.chunk.dtype,
      page: h.chunk.page,
      start: h.chunk.start,
      end: h.chunk.end,
      heading: h.chunk.heading,
      text: h.chunk.text,
      fused: h.score,
      bm25: h.bm25,
      cosine: h.cos,
    }));
    return { query: q, hits };
  });
}
