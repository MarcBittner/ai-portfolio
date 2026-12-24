import { AUTH_UNITS, PEOPLE, SERVICES, type Visit } from "./data.js";

export interface Issue { rule: "missing-element" | "off-site" | "overlap" | "over-authorization" | "service-mismatch"; text: string }

export const minutes = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
/** Demo rounding rule: whole 15-minute units, a remainder of 8 minutes or more counts. */
export const unitsFor = (start: string, end: string) => Math.max(0, Math.floor((minutes(end) - minutes(start) + 7) / 15));

/** The six data elements the 21st Century Cures Act requires an EVV record to capture. */
export function missingElements(v: Visit): string[] {
  const six: [string, unknown][] = [
    ["type of service", v.service], ["individual receiving", v.personId], ["date", v.date],
    ["location", v.location], ["individual providing", v.staffId], ["start and end time", v.start && v.end],
  ];
  return six.filter(([, value]) => !value).map(([name]) => name);
}

export interface Fixes { end?: string; service?: Visit["service"]; location?: string; siteReason?: string; maxUnits?: number }
export const applyFix = (v: Visit, f: Fixes = {}): Visit => ({ ...v, end: f.end ?? v.end, service: f.service ?? v.service, location: f.location ?? v.location });

export function overlapping(v: Visit, all: Visit[]): Visit | undefined {
  if (!v.start || !v.end) return undefined;
  return all.find((o) => o.id !== v.id && o.staffId === v.staffId && o.date === v.date && o.start && o.end &&
    minutes(o.start) < minutes(v.end!) && minutes(v.start!) < minutes(o.end));
}

export interface Line { visitId: string; code: string; units: number; cents: number }
export interface Checked { visit: Visit; issues: Issue[]; units: number }

/** Checks every visit in date order, drawing down each authorization as it goes. */
export function checkAll(visits: Visit[], fixes: Record<string, Fixes>, serviceOf: (id: string) => Visit["service"] | undefined): Checked[] {
  const fixed = visits.map((v) => applyFix(v, fixes[v.id]));
  const left = { ...AUTH_UNITS };
  return fixed.map((visit) => {
    const fix = fixes[visit.id] ?? {};
    const issues: Issue[] = [];
    const missing = missingElements(visit);
    if (missing.length) issues.push({ rule: "missing-element", text: `Missing EVV element: ${missing.join(", ")}` });
    const person = PEOPLE.find((p) => p.id === visit.personId)!;
    if (visit.location && visit.milesFromHome !== null && visit.milesFromHome > 0.25 && !visit.awayReason && !fix.siteReason)
      issues.push({ rule: "off-site", text: `${visit.milesFromHome} miles from ${person.home.replace("Home, ", "home on ")} with no location reason` });
    const clash = overlapping(visit, fixed);
    if (clash) issues.push({ rule: "overlap", text: `Same staff member also clocked in on ${clash.id} for an overlapping time` });
    const scheduled = serviceOf(visit.id);
    if (scheduled && visit.service && scheduled !== visit.service)
      issues.push({ rule: "service-mismatch", text: `Billed as ${SERVICES[visit.service].name}, scheduled as ${SERVICES[scheduled].name}` });
    let units = visit.start && visit.end ? unitsFor(visit.start, visit.end) : 0;
    if (fix.maxUnits !== undefined) units = Math.min(units, fix.maxUnits);
    const remaining = left[visit.personId] ?? 0;
    if (units > remaining) issues.push({ rule: "over-authorization", text: `${units} units claimed, ${remaining} left on the authorization` });
    else if (!issues.length) left[visit.personId] = remaining - units;
    return { visit, issues, units };
  });
}

export const claimLine = (c: Checked): Line => ({
  visitId: c.visit.id, code: SERVICES[c.visit.service!].code, units: c.units, cents: c.units * SERVICES[c.visit.service!].rateCents,
});
