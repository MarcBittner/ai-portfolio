import { calloutOf, type Measurement } from "./engineering.js";

export interface Rejected { line: number; text: string; reason: string }

export function parseCsv(csv: string, serials: Set<string>): { rows: Measurement[]; rejected: Rejected[] } {
  const rows = new Map<string, Measurement>();
  const rejected: Rejected[] = [];
  csv.split(/\r?\n/).forEach((raw, i) => {
    const text = raw.trim();
    if (!text || /^serial\s*,/i.test(text)) return;
    const [serial = "", feature = "", value = "", ...rest] = text.split(",").map((s) => s.trim());
    const n = Number(value);
    const reason = rest.length || !value ? "needs exactly serial,feature,value"
      : !serials.has(serial) ? `unknown serial ${serial}`
      : !calloutOf(feature) ? `unknown feature ${feature}`
      : !Number.isFinite(n) || n <= 0 || n > 1000 ? "value is not a length in mm (wrong units?)"
      : null;
    if (reason) rejected.push({ line: i + 1, text: text.slice(0, 80), reason });
    else rows.set(`${serial}|${feature}`, { serial, feature, value: n });
  });
  return { rows: [...rows.values()], rejected };
}
