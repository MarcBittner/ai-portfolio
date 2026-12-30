export type Unit = "cy" | "lf" | "sf" | "ea";
export type Line = { id: string; name: string; unit: Unit; rate: number; scheduled: number; prior: number; words: string[] };
export type Worker = { name: string; hours: number };
export type Docket = { id: string; date: string; crew: string; lineId: string | null; qty: number; unit: Unit; signedBy: string | null; excluded?: boolean; workers: Worker[] };
export type Hold = "duplicate" | "no-line" | "wrong-unit" | "unsigned" | "over-schedule";
export type Checked = { docket: Docket; hold: Hold | null; claimQty: number; overQty: number; heldCents: number };
export type ClaimLine = { line: Line; thisQty: number; thisCents: number; toDateQty: number; percent: number };
export type Claim = { checked: Checked[]; lines: ClaimLine[]; grossCents: number; retentionCents: number; dueCents: number; heldCents: number };

export const RETENTION = 0.05;

const sameWork = (a: Docket, b: Docket) => a.date === b.date && a.crew === b.crew && a.lineId === b.lineId && a.qty === b.qty && a.unit === b.unit;

export function duplicates(dockets: Docket[]): Set<string> {
  const out = new Set<string>();
  const live = dockets.filter((d) => !d.excluded);
  live.forEach((d, i) => {
    if (live.slice(0, i).some((e) => sameWork(d, e))) out.add(d.id);
  });
  return out;
}

export function buildClaim(lines: Line[], dockets: Docket[]): Claim {
  const byId = new Map(lines.map((l) => [l.id, l]));
  const left = new Map(lines.map((l) => [l.id, Math.max(0, l.scheduled - l.prior)]));
  const claimed = new Map(lines.map((l) => [l.id, 0]));
  const dup = duplicates(dockets);
  const ordered = dockets.filter((d) => !d.excluded).sort((a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id));
  const checked: Checked[] = ordered.map((docket) => {
    const line = docket.lineId ? byId.get(docket.lineId) : undefined;
    const value = line && line.unit === docket.unit ? Math.round(docket.qty * line.rate) : 0;
    const held = (hold: Hold): Checked => ({ docket, hold, claimQty: 0, overQty: 0, heldCents: hold === "duplicate" ? 0 : value });
    if (dup.has(docket.id)) return held("duplicate");
    if (!line) return held("no-line");
    if (line.unit !== docket.unit) return held("wrong-unit");
    if (!docket.signedBy) return held("unsigned");
    const claimQty = Math.min(docket.qty, left.get(line.id)!);
    const overQty = docket.qty - claimQty;
    left.set(line.id, left.get(line.id)! - claimQty);
    claimed.set(line.id, claimed.get(line.id)! + claimQty);
    return { docket, hold: overQty > 0 ? "over-schedule" : null, claimQty, overQty, heldCents: Math.round(overQty * line.rate) };
  });
  const claimLines = lines.map((line) => {
    const thisQty = claimed.get(line.id)!;
    const toDateQty = line.prior + thisQty;
    return { line, thisQty, thisCents: Math.round(thisQty * line.rate), toDateQty, percent: line.scheduled ? Math.round((toDateQty / line.scheduled) * 100) : 0 };
  });
  const grossCents = claimLines.reduce((s, l) => s + l.thisCents, 0);
  const retentionCents = Math.round(grossCents * RETENTION);
  return { checked, lines: claimLines, grossCents, retentionCents, dueCents: grossCents - retentionCents, heldCents: checked.reduce((s, c) => s + c.heldCents, 0) };
}

export type PayDay = { name: string; date: string; hours: number; ordinary: number; x15: number; x2: number; cents: number; unbilled: boolean; long: boolean };

export function splitHours(date: string, hours: number): { ordinary: number; x15: number; x2: number } {
  const day = new Date(date + "T12:00:00Z").getUTCDay();
  if (day === 0) return { ordinary: 0, x15: 0, x2: hours };
  if (day === 6) return { ordinary: 0, x15: Math.min(hours, 2), x2: Math.max(0, hours - 2) };
  return { ordinary: Math.min(hours, 8), x15: Math.min(Math.max(0, hours - 8), 2), x2: Math.max(0, hours - 10) };
}

export function payDays(dockets: Docket[], rates: Record<string, number>, claim: Claim): PayDay[] {
  const held = new Set(claim.checked.filter((c) => c.hold && c.hold !== "over-schedule").map((c) => c.docket.id));
  const dup = duplicates(dockets);
  const days = new Map<string, { name: string; date: string; hours: number; unbilled: boolean }>();
  for (const d of dockets) {
    if (d.excluded || dup.has(d.id)) continue;
    for (const w of d.workers) {
      const key = `${w.name}|${d.date}`;
      const day = days.get(key) ?? { name: w.name, date: d.date, hours: 0, unbilled: false };
      day.hours += w.hours;
      day.unbilled ||= held.has(d.id);
      days.set(key, day);
    }
  }
  return [...days.values()]
    .sort((a, b) => a.date.localeCompare(b.date) || a.name.localeCompare(b.name))
    .map((d) => {
      const s = splitHours(d.date, d.hours);
      const cents = Math.round((rates[d.name] ?? 0) * (s.ordinary + 1.5 * s.x15 + 2 * s.x2));
      return { ...d, ...s, cents, long: d.hours > 12 };
    });
}

export type Draft = { date: string | null; crew: string | null; lineId: string | null; qty: number | null; unit: Unit | null; signedBy: string | null; workers: Worker[]; missing: string[] };

export function readMessage(text: string, lines: Line[], year = 2026): Draft {
  const date = text.match(/\b(\d{1,2})\/(\d{1,2})\b/);
  const month = date ? Number(date[1]) : 0;
  const dom = date ? Number(date[2]) : 0;
  const iso = month >= 1 && month <= 12 && dom >= 1 && dom <= new Date(Date.UTC(year, month, 0)).getUTCDate() ? `${year}-${String(month).padStart(2, "0")}-${String(dom).padStart(2, "0")}` : null;
  const crew = text.match(/\bcrew\s+([A-Za-z0-9]+)/i);
  const amount = text.match(/(\d+(?:\.\d+)?)\s*(cy|lf|sf|ea)\b/i);
  const lower = text.toLowerCase();
  const hits = lines.filter((l) => l.words.some((w) => lower.includes(w)));
  const signed = text.match(/signed(?:\s+off)?\s+by\s+([A-Z][\w.'-]*(?:\s+[A-Z][\w'-]+)?)/i);
  const workers = [...text.matchAll(/\b([A-Z][a-z]+)\s+(\d+(?:\.\d+)?)\s*h(?:rs?|ours?)?\b/g)].map((m) => ({ name: m[1], hours: Number(m[2]) }));
  const draft: Draft = {
    date: iso,
    crew: crew ? crew[1].toUpperCase() : null,
    lineId: hits.length === 1 ? hits[0].id : null,
    qty: amount ? Number(amount[1]) : null,
    unit: amount ? (amount[2].toLowerCase() as Unit) : null,
    signedBy: signed ? signed[1].trim() : null,
    workers,
    missing: [],
  };
  if (!draft.date) draft.missing.push("date (month/day)");
  if (!draft.crew) draft.missing.push("crew");
  if (draft.qty === null) draft.missing.push("quantity with unit (cy, lf, sf, ea)");
  return draft;
}
