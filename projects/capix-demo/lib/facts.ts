import {
  AS_OF, COMPANY_BY_ID, SECTOR_PHRASE, SOURCES, STAGE_LABEL, type Sector, type SourceKind, type Stage,
} from "./universe";

export interface Evidence {
  source: string;
  kind: SourceKind;
  date: string;
  snippet: string;
  start: number;
  end: number;
  stale: boolean;
}
export interface RoundEvent { stage: Stage; amt: number; ym: string; evidence: Evidence; corroborated: boolean }
export interface Fact<T> { value: T; evidence: Evidence; confidence: number }

export const STALE_DAYS = 400;
export const ageDays = (date: string) => Math.round((Date.parse(AS_OF) - Date.parse(date)) / 86400000);
const BASE: Record<SourceKind, number> = { website: 0.92, report: 0.88, job: 0.8 };

export function confidence(kind: SourceKind, date: string, corroborated = false): number {
  const c = BASE[kind] * (ageDays(date) > STALE_DAYS ? 0.55 : 1) + (corroborated ? 0.05 : 0);
  return Math.round(Math.min(c, 0.99) * 100) / 100;
}

const STAGE_BY_LABEL = new Map(Object.entries(STAGE_LABEL).map(([k, v]) => [v.toLowerCase(), k as Stage]));
const MON = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const ROUND_SITE = /In ([A-Z][a-z]+) (\d{4}) (.+?) closed an? (Pre-seed|Seed|Series [A-C]) round of \$(\d+)M/;
const ROUND_REPORT = /(.+?) announced an? (Pre-seed|Seed|Series [A-C]) of \$(\d+)M in ([A-Z][a-z]+) (\d{4})/;

function ev(sourceId: string, paraText: string, m: RegExpExecArray, kind: SourceKind, date: string): Evidence {
  const start = m.index;
  const dot = paraText.indexOf(".", start + m[0].length);
  const end = dot < 0 ? paraText.length : dot + 1;
  return { source: sourceId, kind, date, snippet: paraText.slice(start, end), start, end, stale: ageDays(date) > STALE_DAYS };
}
const ym = (mon: string, year: string) => `${year}-${String(MON.indexOf(mon.toLowerCase()) + 1).padStart(2, "0")}`;

export function roundsOf(companyId: string): RoundEvent[] {
  const out: RoundEvent[] = [];
  for (const s of SOURCES) {
    for (const p of s.paras) {
      if (p.company !== companyId) continue;
      let m = ROUND_SITE.exec(p.text);
      if (m) out.push({ stage: STAGE_BY_LABEL.get(m[4].toLowerCase())!, amt: Number(m[5]), ym: ym(m[1], m[2]), evidence: ev(s.id, p.text, m, s.kind, s.date), corroborated: false });
      m = ROUND_REPORT.exec(p.text);
      if (m) out.push({ stage: STAGE_BY_LABEL.get(m[2].toLowerCase())!, amt: Number(m[3]), ym: ym(m[4], m[5]), evidence: ev(s.id, p.text, m, s.kind, s.date), corroborated: false });
    }
  }
  out.sort((a, b) => (a.ym < b.ym ? 1 : a.ym > b.ym ? -1 : 0));
  for (const e of out) e.corroborated = out.some((o) => o !== e && o.stage === e.stage && o.ym === e.ym && o.evidence.source !== e.evidence.source);
  return out;
}

export function latestRound(companyId: string): Fact<RoundEvent> | null {
  const e = roundsOf(companyId)[0];
  return e ? { value: e, evidence: e.evidence, confidence: confidence(e.evidence.kind, e.evidence.date, e.corroborated) } : null;
}

export function sectorFact(companyId: string): Fact<Sector> | null {
  const c = COMPANY_BY_ID.get(companyId)!;
  const phrase = SECTOR_PHRASE[c.sector];
  for (const s of SOURCES) {
    for (const p of s.paras) {
      const i = p.company === companyId ? p.text.indexOf(phrase) : -1;
      if (i >= 0) {
        const dot = p.text.indexOf(".", i);
        const end = dot < 0 ? p.text.length : dot + 1;
        const start = 0;
        return {
          value: c.sector,
          evidence: { source: s.id, kind: s.kind, date: s.date, snippet: p.text.slice(start, end), start, end, stale: ageDays(s.date) > STALE_DAYS },
          confidence: confidence(s.kind, s.date),
        };
      }
    }
  }
  return null;
}

const HQ_SITE = /Headquartered in ([^.]+)\./;
const HQ_JOB = /Location: ([^(.]+?) \(hybrid\)\./;
export function hqFact(companyId: string): Fact<string> | null {
  let best: Fact<string> | null = null;
  for (const s of SOURCES) {
    for (const p of s.paras) {
      if (p.company !== companyId) continue;
      const m = (s.kind === "website" ? HQ_SITE : s.kind === "job" ? HQ_JOB : null)?.exec(p.text);
      if (!m) continue;
      const f: Fact<string> = { value: m[1], evidence: ev(s.id, p.text, m, s.kind, s.date), confidence: confidence(s.kind, s.date) };
      if (!best || f.confidence > best.confidence) best = f;
    }
  }
  return best;
}

export function openRoles(companyId: string): Evidence[] {
  const out: Evidence[] = [];
  for (const s of SOURCES) {
    if (s.kind !== "job" || s.company !== companyId || ageDays(s.date) > 90) continue;
    const t = s.paras[0].text;
    out.push({ source: s.id, kind: "job", date: s.date, snippet: t.slice(0, t.indexOf(".") + 1), start: 0, end: t.indexOf(".") + 1, stale: false });
  }
  return out;
}
