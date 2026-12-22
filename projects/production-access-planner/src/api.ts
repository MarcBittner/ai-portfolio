import { plan, WINDOWS, type Options } from "./plan.js";
import { buildWorld } from "./world.js";

const world = buildWorld();

export function parseOptions(q: URLSearchParams): Options | null {
  const window = Number(q.get("window") ?? 60);
  const budget = Number(q.get("budget") ?? 10);
  if (!(WINDOWS as readonly number[]).includes(window) || !(budget >= 0 && budget <= 20)) return null;
  return { window, budget, onRequest: q.getAll("onRequest").slice(0, 200) };
}

export function planResponse(opts: Options) {
  return {
    ...plan(world, opts),
    people: world.people,
    permissions: world.permissions,
    systems: world.systems,
  };
}
