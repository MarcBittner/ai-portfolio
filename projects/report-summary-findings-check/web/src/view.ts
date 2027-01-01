export type Fix = { index: number; before: string; after: string };
export type Remark = {
  id: string;
  type: "side" | "size" | "certainty" | "unsupported" | "missing" | "unread";
  summary: number | null;
  findings: number[];
  message: string;
  status: "open" | "accepted" | "refused";
  fix: Fix | null;
};
export type Source = "recorded" | "live" | "rules";
export type Sentence = { text: string; source: Source };
export type SummarySentence = Sentence & { rests_on: number[]; claims: number };
export type View = {
  report: { id: string; title: string };
  findings: Sentence[];
  summary: SummarySentence[];
  remarks: Remark[];
  can_sign: boolean;
  blocked: string;
  signed: { who: string; at: string } | null;
  reopened: boolean;
  log: { at: string; who: string; what: string; before: string | null; after: string | null }[];
};

export const TITLES: Record<Remark["type"], string> = {
  side: "Side differs",
  size: "Size differs",
  certainty: "Certainty differs",
  unsupported: "Not supported by the findings",
  missing: "Urgent finding missing",
  unread: "Could not be compared",
};

export type Row = { summary: number | null; findings: number[]; remarks: Remark[] };

/** One row per summary sentence, then one per remark about something the summary does not say. */
export function rows(view: View): Row[] {
  const said: Row[] = view.summary.map((sentence, i) => {
    const remarks = view.remarks.filter((r) => r.summary === i);
    const findings = new Set([...sentence.rests_on, ...remarks.flatMap((r) => r.findings)]);
    return { summary: i, findings: [...findings].sort((a, b) => a - b), remarks };
  });
  const unsaid = view.remarks.filter((r) => r.summary === null);
  return [...said, ...unsaid.map((r) => ({ summary: null, findings: r.findings, remarks: [r] }))];
}

export const isOpen = (r: Remark) => r.status !== "refused";
