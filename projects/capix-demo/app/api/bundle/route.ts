import { guard } from "@/lib/http";
import { COMPANIES, GUIDED_QUERIES, SOURCES } from "@/lib/universe";
import { SAMPLE_CSV } from "@/lib/crm";
import { FUNDS } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET() {
  return guard(() => ({
    synthetic: true,
    guided_queries: GUIDED_QUERIES,
    funds: Object.entries(FUNDS).map(([id, name]) => ({ id, name })),
    counts: {
      companies: COMPANIES.length,
      websites: SOURCES.filter((s) => s.kind === "website").length,
      reports: SOURCES.filter((s) => s.kind === "report").length,
      jobs: SOURCES.filter((s) => s.kind === "job").length,
    },
    companies: COMPANIES.map((c) => ({ id: c.id, name: c.name, sector: c.sector })),
    sample_csv: SAMPLE_CSV,
  }));
}
