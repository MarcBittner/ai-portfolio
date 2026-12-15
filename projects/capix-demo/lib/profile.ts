import { ageDays, hqFact, latestRound, openRoles, roundsOf, sectorFact, type Evidence } from "./facts";
import { AS_OF, COMPANY_BY_ID, PREV_REFRESH, SOURCES, STAGE_LABEL } from "./universe";

export interface TimelineEvent { date: string; kind: string; summary: string; source: string; changed: boolean }

export function freshness(date: string): { label: "fresh" | "aging" | "stale"; newest: string; age_days: number } {
  const d = ageDays(date);
  return { label: d <= 45 ? "fresh" : d <= 180 ? "aging" : "stale", newest: date, age_days: d };
}

export function profile(id: string) {
  const co = COMPANY_BY_ID.get(id);
  if (!co) return null;
  const timeline: TimelineEvent[] = [];
  for (const s of SOURCES) {
    for (const p of s.paras) {
      if (p.company !== id) continue;
      if (s.kind === "website") {
        timeline.push({ date: s.date, kind: "website change", summary: co.siteNews && s.date > PREV_REFRESH ? `Page updated: ${co.siteNews}` : "Website snapshot refreshed", source: s.id, changed: s.date > PREV_REFRESH });
      } else if (s.kind === "report") {
        timeline.push({ date: s.date, kind: "investor report", summary: p.text, source: s.id, changed: s.date > PREV_REFRESH });
      } else {
        timeline.push({ date: s.date, kind: "job posting", summary: s.title, source: s.id, changed: s.date > PREV_REFRESH });
      }
    }
  }
  timeline.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  const newest = timeline.length ? timeline[0].date : AS_OF;
  const stage = latestRound(id), hq = hqFact(id), sector = sectorFact(id), roles = openRoles(id);
  const field = (name: string, value: string | null, confidence: number | null, evidence: Evidence | null) => ({ field: name, value, confidence, evidence });
  const prevSentences = new Set(co.sitePrev.split(/(?<=\.)\s+/));
  const added = co.site.split(/(?<=\.)\s+/).filter((x) => !prevSentences.has(x));
  return {
    company: { id: co.id, name: co.name, sector: co.sector },
    freshness: freshness(newest),
    fields: [
      field("sector", sector?.value ?? null, sector?.confidence ?? null, sector?.evidence ?? null),
      field("headquarters", hq?.value ?? null, hq?.confidence ?? null, hq?.evidence ?? null),
      field("last round", stage ? `${STAGE_LABEL[stage.value.stage]} $${stage.value.amt}M, ${stage.value.ym}` : null, stage?.confidence ?? null, stage?.evidence ?? null),
      field("open roles", roles.length ? `${roles.length}` : null, roles.length ? 0.8 : null, roles[0] ?? null),
    ],
    rounds: roundsOf(id).length,
    timeline,
    changes: {
      since: PREV_REFRESH,
      website_added: added,
      new_events: timeline.filter((t) => t.changed).map((t) => `${t.date} ${t.kind}`),
    },
  };
}
