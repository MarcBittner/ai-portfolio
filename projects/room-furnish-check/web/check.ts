import { bySku, KIND_WORD, type Item, type Kind, type Room, type Wall } from "./data";

export type Piece = { sku: string; x: number; z: number; rot: number };
export type Rect = { x0: number; x1: number; z0: number; z1: number };
export type CheckId = "list" | "room" | "door" | "walk" | "window" | "budget";
export type Check = { id: CheckId; label: string; ok: boolean; detail: string };
export type Report = { checks: Check[]; ok: boolean; total: number; flags: string[][]; paths: [number, number][][] };

export const WALK = 36;
const STEP = 2;
// Pieces a person has to walk up to.
const VISITED: Kind[] = ["sofa", "armchair", "bed", "chair", "bookcase", "dresser"];

export function footprint(p: Piece): Rect {
  const i = bySku.get(p.sku)!;
  const turned = p.rot === 90 || p.rot === 270;
  const w = turned ? i.d : i.w, d = turned ? i.w : i.d;
  return { x0: p.x - w / 2, x1: p.x + w / 2, z0: p.z - d / 2, z1: p.z + d / 2 };
}

const overlap = (a: Rect, b: Rect) => a.x0 < b.x1 - 0.01 && b.x0 < a.x1 - 0.01 && a.z0 < b.z1 - 0.01 && b.z0 < a.z1 - 0.01;

function onWall(room: Room, wall: Wall, from: number, to: number, depth: number): Rect {
  if (wall === "back") return { x0: from, x1: to, z0: 0, z1: depth };
  if (wall === "front") return { x0: from, x1: to, z0: room.d - depth, z1: room.d };
  if (wall === "left") return { x0: 0, x1: depth, z0: from, z1: to };
  return { x0: room.w - depth, x1: room.w, z0: from, z1: to };
}

export function hinge(room: Room): [number, number] {
  const { wall, at, width, hinge: h } = room.door;
  const along = h === "low" ? at : at + width;
  if (wall === "back") return [along, 0];
  if (wall === "front") return [along, room.d];
  if (wall === "left") return [0, along];
  return [room.w, along];
}

/** The door sweeps the part of a circle around its hinge that lies inside the door's square. */
export function inSwing(room: Room, r: Rect): boolean {
  const q = onWall(room, room.door.wall, room.door.at, room.door.at + room.door.width, room.door.width);
  const c = { x0: Math.max(r.x0, q.x0), x1: Math.min(r.x1, q.x1), z0: Math.max(r.z0, q.z0), z1: Math.min(r.z1, q.z1) };
  if (c.x0 >= c.x1 || c.z0 >= c.z1) return false;
  const [hx, hz] = hinge(room);
  const dx = Math.max(c.x0 - hx, 0, hx - c.x1), dz = Math.max(c.z0 - hz, 0, hz - c.z1);
  return Math.hypot(dx, dz) < room.door.width - 0.01;
}

/** Moves a 36 by 36 inch square over the floor, 2 inches at a time, starting inside the door. */
function walk(room: Room, rects: Rect[]) {
  const half = WALK / 2;
  const nx = Math.floor((room.w - WALK) / STEP) + 1, nz = Math.floor((room.d - WALK) / STEP) + 1;
  const square = (k: number): Rect => {
    const x = (k % nx) * STEP, z = Math.floor(k / nx) * STEP;
    return { x0: x, x1: x + WALK, z0: z, z1: z + WALK };
  };
  const free = (k: number) => !rects.some((r) => overlap(square(k), r));
  const d = onWall(room, room.door.wall, room.door.at, room.door.at + room.door.width, WALK);
  const idx = (v: number, n: number) => Math.min(n - 1, Math.max(0, Math.round(v / STEP)));
  const start = idx((d.z0 + d.z1) / 2 - half, nz) * nx + idx((d.x0 + d.x1) / 2 - half, nx);
  const prev = new Int32Array(nx * nz).fill(-2);
  const order: number[] = [];
  if (free(start)) { prev[start] = -1; order.push(start); }
  for (let h = 0; h < order.length; h++) {
    const k = order[h], x = k % nx;
    for (const n of [x > 0 ? k - 1 : -1, x < nx - 1 ? k + 1 : -1, k - nx, k + nx]) {
      if (n < 0 || n >= nx * nz || prev[n] !== -2 || !free(n)) continue;
      prev[n] = k;
      order.push(n);
    }
  }
  const pathTo = (target: Rect): [number, number][] | null => {
    const end = order.find((k) => {
      const s = square(k);
      return Math.max(target.x0 - s.x1, s.x0 - target.x1, 0) <= STEP && Math.max(target.z0 - s.z1, s.z0 - target.z1, 0) <= STEP;
    });
    if (end === undefined) return null;
    const path: [number, number][] = [];
    for (let k = end; k >= 0; k = prev[k]) path.push([square(k).x0 + half, square(k).z0 + half]);
    return path.reverse();
  };
  return { pathTo, entered: order.length > 0 };
}

export const itemOf = (p: Piece): Item => bySku.get(p.sku)!;
const lower = (p: Piece) => itemOf(p).name.toLowerCase();
export const money = (n: number) => "$" + n.toLocaleString("en-US");

export function check(room: Room, all: Piece[], budget = room.budget): Report {
  const pieces = all.filter((p) => bySku.has(p.sku));
  const flags: string[][] = pieces.map(() => []);
  const rects = pieces.map(footprint);
  const fails: Record<CheckId, string[]> = { list: [], room: [], door: [], walk: [], window: [], budget: [] };
  const add = (id: CheckId, i: number, short: string, long: string) => { flags[i].push(short); fails[id].push(long); };

  if (pieces.length !== all.length) fails.list.push("A piece is not in the catalogue.");
  if (all.length < 5 || all.length > 6) fails.list.push(`There are ${all.length} pieces; it takes five or six.`);
  for (const k of room.needs) if (!pieces.some((p) => itemOf(p).kind === k)) fails.list.push(`There is no ${KIND_WORD[k]}.`);

  const named = (i: number) => `${lower(pieces[i])} (${i + 1})`;
  pieces.forEach((p, i) => {
    const r = rects[i];
    const out = Math.max(-r.x0, r.x1 - room.w, -r.z0, r.z1 - room.d);
    if (out > 0.01) add("room", i, "through a wall", `The ${named(i)} goes ${Math.ceil(out)} in past a wall.`);
    for (let j = i + 1; j < pieces.length; j++) {
      if (!overlap(r, rects[j])) continue;
      add("room", i, "overlaps", `The ${named(i)} and the ${named(j)} stand in the same space.`);
      flags[j].push("overlaps");
    }
    if (inSwing(room, r)) add("door", i, "blocks the door", `The ${named(i)} is in the swing of the door.`);
    const w = room.window;
    const item = itemOf(p);
    if (item.h > w.sill && overlap(r, onWall(room, w.wall, w.at, w.at + w.width, 8)))
      add("window", i, "covers the window", `The ${named(i)} is ${item.h} in tall and stands in front of the window, which starts ${w.sill} in up.`);
  });

  const way = walk(room, rects);
  const paths: [number, number][][] = [];
  if (!way.entered) fails.walk.push(`A ${WALK}-inch square does not fit inside the door.`);
  pieces.forEach((p, i) => {
    if (!VISITED.includes(itemOf(p).kind)) return;
    const path = way.pathTo(rects[i]);
    if (path) paths.push(path);
    else add("walk", i, `no ${WALK}-inch way here`, `No way ${WALK} inches wide leads from the door to the ${named(i)}.`);
  });

  const total = pieces.reduce((s, p) => s + itemOf(p).price, 0);
  if (total > budget && pieces.length) {
    const i = pieces.reduce((m, p, k) => (itemOf(p).price > itemOf(pieces[m]).price ? k : m), 0);
    add("budget", i, `over budget by ${money(total - budget)}`,
      `The total is ${money(total)}, ${money(total - budget)} over ${money(budget)}. The ${named(i)} costs most.`);
  }

  const make = (id: CheckId, label: string, good: string): Check =>
    ({ id, label, ok: !fails[id].length, detail: fails[id].length ? fails[id].join(" ") : good });
  const checks = [
    make("list", "Five or six catalogue pieces", `${pieces.length} pieces, ${room.needs.map((k) => KIND_WORD[k]).join(" and ")} included.`),
    make("room", "Every piece inside the room", "None goes through a wall or into another piece."),
    make("door", "Door can open", `Nothing inside its ${room.door.width}-inch swing.`),
    make("walk", `${WALK}-inch walkway from the door`, `It reaches all ${paths.length} pieces you walk up to.`),
    make("window", "Window stays clear", "Nothing taller than the sill stands in front of it."),
    make("budget", "Within budget", `${money(total)} of ${money(budget)}.`),
  ];
  return { checks, ok: checks.every((c) => c.ok), total, flags, paths };
}

/** What differs between two tries, worked out from the two lists. */
export function changes(before: Piece[], after: Piece[]): string[] {
  const left = [...before];
  const out: string[] = [];
  const added: Piece[] = [];
  for (const p of after) {
    const i = left.findIndex((q) => q.sku === p.sku);
    if (i < 0) { added.push(p); continue; }
    const [q] = left.splice(i, 1);
    const dist = Math.round(Math.hypot(p.x - q.x, p.z - q.z));
    const turned = p.rot !== q.rot;
    if (dist >= 1 || turned)
      out.push(`${itemOf(p).name}: ${[dist >= 1 ? `moved ${dist} in` : "", turned ? "turned" : ""].filter(Boolean).join(" and ")}`);
  }
  for (const p of added) out.push(`Added: ${lower(p)}`);
  for (const q of left) out.push(`Took out: ${lower(q)}`);
  return out;
}
