import { DEFAULT_TENANT, GUIDED_QUESTIONS } from "@/lib/corpus";
import { guard, hdr } from "@/lib/http";
import { PROJECT, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    const { base, index } = tenantIndex(xTenant, xSession);
    return {
      tenant: base,
      project: PROJECT,
      guided_questions: base === DEFAULT_TENANT ? GUIDED_QUESTIONS : [],
      docs: [...index.docs.values()].map((d) => ({
        id: d.id, file: d.file, title: d.title, type: d.dtype, date: d.date,
        pages: d.pages.map((p) => ({ scan: p.info.scan, rotation: p.info.rotation, repaired_chars: p.info.repaired_chars, redactions: p.redactions })),
      })),
    };
  });
}
