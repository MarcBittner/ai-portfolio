import { SEGMENTS } from "./city";
import { distanceTo } from "./geo";
import type { Store } from "./store";
import type { DefectType, SegmentView } from "./types";

export type Query = { minGrade?: number; type?: DefectType; near?: "creek" | "school"; radiusM?: number };

export function runQuery(store: Store, q: Query): { segments: SegmentView[]; matched: string[]; sql: string; params: unknown[] } {
  const radius = q.radiusM ?? 100;
  const matched = SEGMENTS.filter((s) => {
    if (q.near && distanceTo(s, q.near) > radius) return false;
    if (!q.minGrade && !q.type) return true;
    return store.findingsFor(s.id).some((f) => f.status !== "rejected" && f.grade >= (q.minGrade ?? 1) && (!q.type || f.type === q.type));
  }).map((s) => s.id);
  return { segments: SEGMENTS.map((s) => store.view(s)), matched, ...toSql(q) };
}

/** The PostGIS statement this filter would be. It is shown to the reader; the demo filters in memory. */
export function toSql(q: Query): { sql: string; params: unknown[] } {
  const params: unknown[] = [];
  const bind = (v: unknown) => `$${params.push(v)}`;
  const where: string[] = [];
  if (q.near) where.push(`ST_DWithin(s.geom, (SELECT geom FROM landmark WHERE name = ${bind(q.near)}), ${bind(q.radiusM ?? 100)})`);
  if (q.minGrade || q.type) {
    const inner = ["f.segment_id = s.id", "f.status <> 'rejected'"];
    if (q.minGrade) inner.push(`f.grade >= ${bind(q.minGrade)}`);
    if (q.type) inner.push(`f.type = ${bind(q.type)}`);
    where.push(`EXISTS (SELECT 1 FROM finding f\n    WHERE ${inner.join("\n      AND ")})`);
  }
  return { sql: `SELECT s.id, s.street, ST_AsGeoJSON(s.geom)\nFROM pipe_segment s${where.length ? `\nWHERE ${where.join("\n  AND ")}` : ""};`, params };
}
