import { ROLES, STAGES, type Board } from "./domain.js";

const str = (v: unknown, max = 600): v is string => typeof v === "string" && v.length <= max;
const num = (v: unknown, lo: number, hi: number) => typeof v === "number" && v >= lo && v <= hi;
const obj = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const list = (v: unknown, ok: (x: Record<string, unknown>) => unknown) => Array.isArray(v) && v.length <= 60 && v.every((x) => obj(x) && ok(x));
const ids = (v: unknown) => Array.isArray(v) && v.length <= 60 && v.every((x) => str(x, 40));

export function isBoard(b: unknown): b is Board {
  return (
    obj(b) &&
    str(b.product) &&
    num(b.pointsPerWeek, 1, 100) &&
    list(b.steps, (s) => str(s.id, 40) && str(s.name) && num(s.minutesPerShift, 0, 1440)) &&
    list(b.observations, (o) => str(o.id, 40) && str(o.stepId, 40) && str(o.speaker) && str(o.text) && ROLES.includes(o.role as never)) &&
    list(
      b.items,
      (i) =>
        str(i.id, 40) &&
        str(i.title) &&
        num(i.points, 1, 100) &&
        STAGES.includes(i.stage as never) &&
        ids(i.observationIds) &&
        ids(i.dependsOn) &&
        obj(i.evidence) &&
        Object.values(i.evidence).every((v) => str(v)) &&
        (i.commitment === undefined || (obj(i.commitment) && str(i.commitment.label) && num(i.commitment.week, 1, 104))),
    )
  );
}
