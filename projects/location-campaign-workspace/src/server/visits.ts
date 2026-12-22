import { RULES, type AudienceSpec, type PlaceRow, type RuleComparison, type RuleId, type VisitRule } from "../shared/types.js";
import type { Db } from "./db.js";

export function ruleById(id: RuleId): VisitRule {
  return RULES.find((r) => r.id === id) ?? RULES[0];
}

// The one definition of a visit; places, audiences and measurement all read through it.
export function visitsSql(rule: VisitRule): string {
  const where = `WHERE dwell >= ${Math.trunc(rule.minDwell)}`;
  return rule.oncePerDay
    ? `(SELECT device, place_id, day, MAX(dwell) AS dwell FROM stays ${where} GROUP BY device, place_id, day)`
    : `(SELECT device, place_id, day, dwell FROM stays ${where})`;
}

export function places(db: Db, ruleId: RuleId): PlaceRow[] {
  const v = visitsSql(ruleById(ruleId));
  const rows = db
    .prepare(
      `SELECT p.id, p.name, p.brand, p.area, COUNT(v.device) AS visits, COUNT(DISTINCT v.device) AS visitors
       FROM places p LEFT JOIN ${v} v ON v.place_id = p.id GROUP BY p.id ORDER BY p.brand DESC, visits DESC`,
    )
    .all() as Omit<PlaceRow, "medianDwell">[];
  const median = db.prepare(
    `SELECT dwell FROM ${v} v WHERE place_id = @id ORDER BY dwell LIMIT 1 OFFSET (SELECT COUNT(*) FROM ${v} w WHERE place_id = @id) / 2`,
  );
  return rows.map((r) => ({ ...r, medianDwell: (median.get({ id: r.id }) as { dwell: number } | undefined)?.dwell ?? 0 }));
}

export function compareRules(db: Db): RuleComparison[] {
  return RULES.map((rule) => ({
    rule,
    visits: (db.prepare(`SELECT COUNT(*) AS n FROM ${visitsSql(rule)}`).get() as { n: number }).n,
  }));
}

export function audienceDevices(db: Db, spec: AudienceSpec): number[] {
  const marks = spec.placeIds.map(() => "?").join(",");
  const v = visitsSql(RULES[0]);
  const exclude = spec.excludeOwnVisitors
    ? `AND v.device NOT IN (SELECT o.device FROM ${v} o JOIN places p ON p.id = o.place_id WHERE p.brand = 'yours')`
    : "";
  const rows = db
    .prepare(
      `SELECT v.device FROM ${v} v WHERE v.place_id IN (${marks}) ${exclude}
       GROUP BY v.device HAVING COUNT(*) >= ? ORDER BY v.device`,
    )
    .all(...spec.placeIds, spec.minVisits) as { device: number }[];
  return rows.map((r) => r.device);
}
