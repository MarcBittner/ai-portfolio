import type { Change, Person, Plan, Promised } from "./model";

export const person = (id: string, minutes: number, owns: string[] = [], away: number[] = []): Person =>
  ({ id, name: id, minutes, owns, away });
export const change = (id: string, over: Partial<Change> = {}): Change =>
  ({ id, title: id, author: "writer", area: "core", risk: "medium", lines: 300, promise: null, ready: 0, waited: 0, missing: [], ...over });
export const promised = (id: string, due: number, over: Partial<Promised> = {}): Promised =>
  ({ id, name: id, due, must: true, kind: "roadmap", ...over });
export const plan = (over: Partial<Plan>): Plan =>
  ({ areas: ["core"], people: [], promises: [], changes: [], repairs: [], reviews: [], bar: { low: 400, medium: 300, high: 200 }, ...over });
