import type { Claim } from "./extract";

const SECTION_ORDER = ["Site control", "Interconnection", "Offtake", "Permits", "Title"];
const ESTABLISHED = ["found", "approved", "corrected"];

export interface MemoRow {
  kind: "fact" | "absent" | "open";
  text: string;
  cite?: string;
  doc?: string | null;
  page?: number | null;
  term: string;
}

export function templateSummary(claims: Claim[]): string {
  const found = claims.filter((c) => ESTABLISHED.includes(c.status));
  const open = claims.filter((c) => c.status === "review" || c.status === "not_found");
  return (
    `${found.length} of ${claims.length} diligence terms are established with a cited source page; ` +
    `${open.length} are open and routed to an expert reviewer ` +
    `(${open.map((c) => c.label.toLowerCase()).join(", ") || "none"}). ` +
    "No open item has been filled with an assumed value."
  );
}

export function buildMemo(claims: Claim[], project: string) {
  const sections = SECTION_ORDER.map((name) => {
    const rows: MemoRow[] = claims
      .filter((c) => c.section === name)
      .map((c): MemoRow => {
        if (ESTABLISHED.includes(c.status)) {
          const cite = c.page ? `${c.doc_title ?? c.doc ?? ""} p.${c.page}` : "reviewer";
          const tag = c.status === "corrected" ? " (reviewer-corrected)" : "";
          return { kind: "fact", text: `${c.label}: ${c.value}${tag}`, cite, doc: c.doc ?? null, page: c.page ?? null, term: c.term };
        }
        if (c.status === "confirmed_absent") return { kind: "absent", text: `${c.label}: confirmed absent from the bundle`, term: c.term };
        return { kind: "open", text: `${c.label}: NOT FOUND - routed to expert. ${c.reason ?? ""}`, term: c.term };
      });
    return { name, rows };
  });
  return {
    project,
    summary: templateSummary(claims),
    summary_label: { source: "template", note: "deterministic template; every number is a verified term" },
    sections,
    open_items: sections.reduce((n, s) => n + s.rows.filter((r) => r.kind === "open").length, 0),
    signoff: "Draft by agent. Not signed: an expert must clear every open item and sign.",
  };
}
