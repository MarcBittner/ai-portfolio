import { addWorkingDays, sayDay, workingDaysBetween } from "./dates";
import { approach, area, between, bottom, deckGrid, facing, gap, gateEdge, gatesNeeded, gateWidth, laneClear, occupantLoad, overlaps, right, seatGrid, wheelchairByCode } from "./rules";
import type { Brief, Check, CheckId, FactGroup, Item, Op, Project, RateKey, Request, Reviewer } from "./types";
import { readViews, type View } from "./views";

export const num = (n: number) => (Math.round(n * 10) / 10).toLocaleString("en-US");
export const usd = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
const some = (list: string[], max = 4) => (list.length > max ? [...list.slice(0, max), `And ${list.length - max} more.`] : list);

export interface GateReading { id: string; name: string; opening: number; clear: number; people: number }
export interface Analysis { views: View[]; installed: number; clear: number; spaces: number; load: number; gates: GateReading[] }
export interface Fact { key: string; label: string; text: string }
export interface Review { id: string; name: string; stage: Reviewer["stage"]; startDay: number; doneDay: number; done: string; changes: { label: string; before: string; after: string }[]; from: string[] }
export interface Result { ids: string[]; plan: Item[]; checks: Check[]; ok: boolean; cost: number; costLines: { label: string; amount: number }[]; analysis: Analysis; reviews: Review[] }

export function applyOps(plan: Item[], ops: Op[]): Item[] {
  let out = [...plan];
  for (const op of ops) {
    if (op.action === "add") out.push(op.item);
    else if (op.action === "remove") out = out.filter((i) => i.id !== op.id);
    else out = out.map((i) => (i.id === op.id ? { ...i, ...op.to } : i));
  }
  return out;
}

const target = (op: Op) => (op.action === "add" ? op.item.id : op.id);

export function withRequest(p: Project, id: string, ops: Op[]): Project {
  return { ...p, requests: p.requests.map((r) => (r.id === id ? { ...r, ops, asked: r.asked ?? r.ops } : r)) };
}

export function analyse(plan: Item[], b: Brief): Analysis {
  const field = plan.find((i) => i.kind === "field")!;
  const views = readViews(plan, field);
  const sum = (kind: View["kind"], key: "installed" | "clear") => views.reduce((s, v) => s + (v.kind === kind ? v[key] : 0), 0);
  const installed = sum("stand", "installed");
  const gates = plan.filter((i) => i.kind === "gate").map((g) => {
    const clear = gateWidth(g, plan, b);
    return { id: g.id, name: g.name, opening: Math.max(g.w, g.d), clear, people: Math.floor((clear * 12) / b.gateInchPerPerson + 1e-6) };
  });
  return { views, installed, clear: sum("stand", "clear"), spaces: sum("wheelchair", "clear"), load: occupantLoad(plan, installed, field), gates };
}

function quantity(i: Item, field: Item): number {
  if (i.kind === "stand") { const g = seatGrid(i, facing(i, field)); return g.rows * g.per; }
  if (i.kind === "wheelchair") { const g = deckGrid(i, facing(i, field)); return g.rows * g.per; }
  if (i.kind === "generator") return 1;
  if (i.kind === "gate") return Math.max(i.w, i.d);
  return area(i);
}

function price(before: Item[], after: Item[], b: Brief) {
  const field = after.find((i) => i.kind === "field") ?? before.find((i) => i.kind === "field")!;
  const old = new Map(before.map((i) => [i.id, i])), now = new Map(after.map((i) => [i.id, i]));
  const lines: { label: string; amount: number }[] = [];
  for (const id of new Set([...old.keys(), ...now.keys()])) {
    const a = old.get(id), z = now.get(id);
    if (a === z) continue;
    const kind = (z ?? a)!.kind;
    const rate = b.rates[kind as RateKey] ?? 0;
    const grown = (z ? quantity(z, field) : 0) - (a ? quantity(a, field) : 0);
    const amount = grown >= 0 ? grown * rate : (grown * rate * b.creditPct) / 100;
    if (Math.abs(amount) > 0.5) lines.push({ label: `${(z ?? a)!.name}: ${!a ? "new" : !z ? "taken out" : grown > 0 ? "larger" : "smaller"}`, amount });
    if (a && z && (a.x !== z.x || a.y !== z.y)) lines.push({ label: `${z.name}: moved, redraw fee`, amount: b.moveFee });
  }
  return { cost: Math.round(lines.reduce((s, l) => s + l.amount, 0)), lines };
}

const spec = (i: Item) => `${num(i.w)} x ${num(i.d)} ft at ${num(i.x)}, ${num(i.y)}${i.h ? `, ${num(i.h)} ft high` : ""}${i.use ? `, ${i.use}` : ""}`;

function facts(plan: Item[], a: Analysis, group: FactGroup): Fact[] {
  const items = (test: (i: Item) => boolean): Fact[] => plan.filter(test).map((i) => ({ key: i.id, label: i.name, text: spec(i) }));
  switch (group) {
    case "views": return a.views.filter((v) => v.kind === "stand").map((v) => ({ key: `v:${v.id}`, label: `${v.name}, seats with a full view`, text: num(v.clear) }));
    case "wheelchair": return a.views.filter((v) => v.kind === "wheelchair").map((v) => ({ key: `w:${v.id}`, label: `${v.name}, spaces with a full view`, text: num(v.clear) }));
    case "broadcast": return items((i) => i.kind === "camera" || i.kind === "vehicle");
    case "hospitality": return items((i) => i.kind === "tent" && (i.use === "hospitality" || i.use === "standing"));
    case "gates": return a.gates.map((g) => ({ key: `g:${g.id}`, label: `${g.name}, clear opening`, text: `${num(g.clear)} ft` }));
    case "load": return [{ key: "load", label: "People on site at peak", text: num(a.load) }];
    case "field": {
      const f = plan.find((i) => i.kind === "field")!;
      return items((i) => i.kind !== "lane" && i.kind !== "gate" && gap(i, f) <= 40);
    }
    case "fire": return items((i) => ["tent", "generator", "vehicle", "structure", "lane"].includes(i.kind));
    case "structures": return items((i) => ["stand", "wheelchair", "camera", "structure", "building"].includes(i.kind));
  }
}

interface Context { plan: Item[]; brief: Brief; reviewers: Reviewer[]; base: Analysis; touched: WeakMap<Request, string[]> }
let context: Context | null = null;

function contextOf(p: Project): Context {
  if (context?.plan !== p.plan || context.brief !== p.brief || context.reviewers !== p.reviewers) {
    context = { plan: p.plan, brief: p.brief, reviewers: p.reviewers, base: analyse(p.plan, p.brief), touched: new WeakMap() };
  }
  return context;
}

function diff(ctx: Context, r: Reviewer, plan: Item[], a: Analysis): Review["changes"] {
  const out: Review["changes"] = [];
  const seen = new Set<string>();
  for (const g of r.watches) {
    const before = new Map(facts(ctx.plan, ctx.base, g).map((f) => [f.key, f]));
    const after = new Map(facts(plan, a, g).map((f) => [f.key, f]));
    for (const key of new Set([...before.keys(), ...after.keys()])) {
      const x = before.get(key), y = after.get(key);
      if (x?.text === y?.text || seen.has(key)) continue;
      seen.add(key);
      out.push({ label: (y ?? x)!.label, before: x?.text ?? "not there", after: y?.text ?? "taken out" });
    }
  }
  return out;
}

function touchedBy(ctx: Context, r: Request): string[] {
  let ids = ctx.touched.get(r);
  if (!ids) {
    const plan = applyOps(ctx.plan, r.ops);
    const a = analyse(plan, ctx.brief);
    ids = ctx.reviewers.filter((v) => diff(ctx, v, plan, a).length).map((v) => v.id);
    ctx.touched.set(r, ids);
  }
  return ids;
}

function planReviews(ctx: Context, taken: Request[], plan: Item[], a: Analysis): Review[] {
  const b = ctx.brief;
  const stage = new Map(ctx.reviewers.map((r) => [r.id, r]));
  const internalDone = (r: Request) =>
    b.drawingDays + Math.max(0, ...touchedBy(ctx, r).map((id) => stage.get(id)!).filter((v) => v.stage === "internal").map((v) => v.days));
  return ctx.reviewers.flatMap((v) => {
    const changes = diff(ctx, v, plan, a);
    if (!changes.length) return [];
    const direct = taken.filter((r) => touchedBy(ctx, r).includes(v.id));
    const from = direct.length ? direct : taken;
    const startDay = v.stage === "internal" ? b.drawingDays : Math.max(...from.map(internalDone));
    const doneDay = startDay + v.days;
    return [{ id: v.id, name: v.name, stage: v.stage, startDay, doneDay, done: addWorkingDays(b.statusDate, doneDay), changes, from: from.map((r) => r.id) }];
  });
}

type Reading = Omit<Check, "id" | "label" | "ok" | "notes"> & { bad: string[]; fine: string };
export const LABEL: Record<CheckId, string> = {
  fits: "Everything fits", lane: "Fire lanes clear", tents: "Tent separation", exits: "Gates for the crowd",
  seats: "Seats with a full view", wheelchair: "Wheelchair spaces", budget: "Cost within contingency", reviews: "Reviews back in time",
};
export const CHECK_ORDER: CheckId[] = ["fits", "lane", "tents", "exits", "seats", "wheelchair", "budget", "reviews"];
/** Cheap checks first, so that a search can stop early. */
const RUN_ORDER: CheckId[] = ["budget", "fits", "lane", "tents", "exits", "wheelchair", "seats", "reviews"];

const mayOverlap = (a: Item, b: Item) => {
  const k = [a.kind, b.kind];
  return k.includes("lane") || (k.includes("stand") && (k.includes("wheelchair") || k.includes("camera")));
};

function readFits(p: Project, taken: Request[], plan: Item[]): Reading {
  const bad: string[] = [], marks: Reading["marks"] = [];
  const by = new Map<string, string>();
  const known = new Set(p.plan.map((i) => i.id));
  for (const r of taken) for (const op of r.ops) {
    const id = target(op);
    const other = by.get(id);
    if (other && other !== r.id) bad.push(`${other} and ${r.id} both change ${id}. Agree one version first.`);
    by.set(id, r.id);
    if (op.action === "add" ? known.has(id) : !known.has(id)) bad.push(`${r.id}: ${id} is ${op.action === "add" ? "already" : "no longer"} on the plan.`);
  }
  const { siteW, siteD } = p.brief;
  plan.forEach((a, n) => {
    if (a.x < 0 || a.y < 0 || right(a) > siteW || bottom(a) > siteD) { bad.push(`${a.name} stands outside the site.`); marks.push({ rect: a, text: "off site" }); }
    if (a.kind === "gate" && !gateEdge(a, p.brief)) { bad.push(`${a.name} is not on the fence line.`); marks.push({ rect: a, text: "off fence" }); }
    if ((a.kind === "stand" || a.kind === "wheelchair") && !facing(a, plan.find((i) => i.kind === "field")!)) bad.push(`${a.name} stands on the field.`);
    for (const b of plan.slice(n + 1)) if (!mayOverlap(a, b) && overlaps(a, b)) {
      bad.push(`${a.name} and ${b.name} overlap.`);
      marks.push({ rect: between(a, b), text: "overlap" });
    }
  });
  return { value: bad.length ? `${bad.length} ${bad.length === 1 ? "clash" : "clashes"}` : "No clash", limit: "no overlap allowed", bad, fine: "Nothing overlaps and nothing stands outside the site.", marks };
}

function readLanes(plan: Item[], b: Brief): Reading {
  const lanes = plan.filter((i) => i.kind === "lane").map((l) => ({ l, r: laneClear(l, plan) }));
  const bad = lanes.filter(({ r }) => r.width < b.laneClear - 1e-6);
  const least = lanes.length ? lanes.reduce((m, x) => (x.r.width < m.r.width ? x : m)) : null;
  return {
    value: least ? `${num(least.r.width)} ft` : "No lane drawn", limit: `${num(b.laneClear)} ft needed`,
    bad: bad.map(({ l, r }) => `${l.name} is down to ${num(r.width)} ft. In the way: ${r.by.map((i) => i.name).join(" and ") || "nothing, the lane itself is too narrow"}.`),
    fine: least ? `The tightest point leaves ${num(least.r.width - b.laneClear)} ft to spare.` : "This plan has no fire lane, so nothing was measured.",
    marks: bad.map(({ l, r }) => ({ rect: r.pinch ?? l, text: `${num(r.width)} ft` })),
  };
}

function readTents(plan: Item[], b: Brief): Reading {
  const tents = plan.filter((i) => i.kind === "tent");
  const bad: string[] = [], marks: Reading["marks"] = [];
  let tight = Infinity;
  const fail = (a: Item, o: { name: string }, g: number, why: string, rect: Reading["marks"][0]["rect"]) => { bad.push(`${a.name} is ${num(g)} ft from ${o.name}. ${why}`); marks.push({ rect, text: `${num(g)} ft` }); };
  const group = new Map(tents.map((t) => [t.id, t.id]));
  const close: [Item, Item, number][] = [];
  tents.forEach((t, n) => {
    const lot = Math.min(t.x, t.y, b.siteW - right(t), b.siteD - bottom(t));
    tight = Math.min(tight, lot);
    if (lot < b.tentGap) fail(t, { name: "the lot line" }, lot, `It needs ${num(b.tentGap)} ft.`, t);
    for (const o of plan) if (["vehicle", "generator", "building", "stand", "structure"].includes(o.kind)) {
      const g = gap(t, o);
      tight = Math.min(tight, g);
      if (g < b.tentGap - 1e-6) fail(t, o, g, `It needs ${num(b.tentGap)} ft.`, between(t, o));
    }
    for (const o of tents.slice(n + 1)) {
      const g = gap(t, o);
      if (g >= b.tentGap - 1e-6) { tight = Math.min(tight, g); continue; }
      if (t.use === "kitchen" || o.use === "kitchen") { fail(t, o, g, `A kitchen tent always needs ${num(b.tentGap)} ft.`, between(t, o)); continue; }
      close.push([t, o, g]);
      const from = group.get(o.id)!, to = group.get(t.id)!;
      for (const [k, v] of group) if (v === from) group.set(k, to);
    }
  });
  let largest = 0;
  for (const [t, o, g] of close) {
    const total = tents.filter((x) => group.get(x.id) === group.get(t.id)).reduce((s, x) => s + area(x), 0);
    largest = Math.max(largest, total);
    if (total > b.tentGroupMax) fail(t, o, g, `Tents this close count as one, at ${num(total)} sq ft. Above ${num(b.tentGroupMax)} they need ${num(b.tentGap)} ft between them.`, between(t, o));
  }
  return {
    value: bad.length ? `${bad.length} too close` : tents.length ? "Kept" : "No tents", limit: `${num(b.tentGap)} ft apart`, bad, marks,
    fine: largest ? `Close tents add up to ${num(largest)} sq ft, below the ${num(b.tentGroupMax)} where they must stand apart.` : tents.length ? `The closest neighbour is ${num(tight)} ft away.` : "Nothing to keep apart.",
  };
}

function readExits(plan: Item[], a: Analysis, b: Brief): Reading {
  const cap = a.gates.reduce((s, g) => s + g.people, 0);
  const bad: string[] = [];
  const need = gatesNeeded(a.load), open = a.gates.filter((g) => g.clear > 0);
  if (cap < a.load) bad.push(`${num(a.load)} people at peak, but the gates pass ${num(cap)}. Short by ${num(((a.load - cap) * b.gateInchPerPerson) / 12)} ft of clear gate.`);
  const pinched = a.gates.filter((g) => g.clear < g.opening - 1e-6);
  if (bad.length) for (const g of pinched) bad.push(`${g.name} opens ${num(g.opening)} ft, but only ${num(g.clear)} ft has a free approach.`);
  if (open.length < need) bad.push(`${num(a.load)} people need ${need} gates. ${open.length} are usable.`);
  const big = open.length ? open.reduce((m, g) => (g.people > m.people ? g : m)) : null;
  const without = cap - (big?.people ?? 0);
  if (big && without < a.load / 2) bad.push(`If ${big.name} is lost, the rest pass ${num(without)}. Half the crowd is ${num(Math.ceil(a.load / 2))}.`);
  const marks = bad.length ? (pinched.length ? pinched : a.gates).map((g) => { const i = plan.find((x) => x.id === g.id)!; return { rect: approach(i, b) ?? i, text: `${num(g.clear)} ft` }; }) : [];
  return { value: `${num(cap)} people`, limit: `${num(a.load)} at peak`, bad, marks, fine: `Room for ${num(cap - a.load)} more. With the largest gate lost the rest pass ${num(without)}.` };
}

const viewMarks = (plan: Item[], a: Analysis, kind: View["kind"]) =>
  a.views.filter((v) => v.kind === kind && v.blocked.length).map((v) => ({ rect: plan.find((i) => i.id === v.id)!, text: `${num(v.blocked.length)} blocked` }));

const lostViews = (a: Analysis, kind: View["kind"], word: string) =>
  a.views.filter((v) => v.kind === kind && v.blocked.length).map((v) => `${v.name}: ${num(v.blocked.length)} of ${num(v.installed)} ${word} cannot see the whole field.`);

function readSeats(plan: Item[], a: Analysis, b: Brief): Reading {
  const short = b.seatsOnSale - a.clear;
  return {
    value: num(a.clear), limit: `${num(b.seatsOnSale)} on sale`, marks: short > 0 ? viewMarks(plan, a, "stand") : [],
    bad: short > 0 ? [`${num(short)} seats on sale would have no full view.`, ...lostViews(a, "stand", "seats")] : [],
    fine: `${num(-short)} spare. ${a.installed - a.clear ? `${num(a.installed - a.clear)} installed seats have a blocked view.` : "No installed seat is blocked."}`,
  };
}

function readWheelchair(plan: Item[], a: Analysis, b: Brief): Reading {
  const code = wheelchairByCode(a.installed);
  const para = Math.ceil((b.paraSeatsOnSale * b.paraWheelchairPct) / 100 - 1e-9);
  const need = Math.max(code, para);
  const why = `The state code asks for ${num(code)} at ${num(a.installed)} seats. The Para Games brief asks for ${num(para)}.`;
  return {
    value: num(a.spaces), limit: `${num(need)} needed`, marks: a.spaces < need ? viewMarks(plan, a, "wheelchair") : [],
    bad: a.spaces < need ? [`${num(need - a.spaces)} short. ${why}`, ...lostViews(a, "wheelchair", "spaces")] : [], fine: [`${num(a.spaces - need)} spare. ${why}`, ...lostViews(a, "wheelchair", "spaces")].join(" "),
  };
}

function readReviews(reviews: Review[], b: Brief): Reading {
  const days = workingDaysBetween(b.statusDate, b.freezeDate);
  const last = reviews.reduce<Review | null>((m, r) => (!m || r.doneDay > m.doneDay ? r : m), null);
  return {
    value: last ? sayDay(last.done) : "None needed", limit: `freeze ${sayDay(b.freezeDate)}`, marks: [],
    bad: reviews.filter((r) => r.doneDay > days).map((r) =>
      `${r.name} answers ${sayDay(r.done)}, ${r.doneDay - days} working ${r.doneDay - days === 1 ? "day" : "days"} after the freeze. The review can only start on ${sayDay(addWorkingDays(b.statusDate, r.startDay))}.`),
    fine: last ? `${last.name} is last, with ${days - last.doneDay} working ${days - last.doneDay === 1 ? "day" : "days"} to spare.` : "Nothing that anybody signed has changed.",
  };
}

/** What a passing package still takes from people in their seats, compared with the signed plan. */
export function viewLosses(before: Analysis, after: Analysis): string[] {
  return after.views.flatMap((v) => {
    const was = before.views.find((x) => x.id === v.id);
    return was && v.blocked.length > was.blocked.length ? [`${v.name}: ${num(v.blocked.length - was.blocked.length)} more ${v.kind === "stand" ? "seats" : "wheelchair spaces"} without a full view.`] : [];
  });
}

export function evaluate(p: Project, ids: string[], opts: { stopAtFirst?: boolean } = {}): Result {
  const b = p.brief;
  const taken = p.requests.filter((r) => ids.includes(r.id));
  const plan = applyOps(p.plan, taken.flatMap((r) => r.ops));
  const { cost, lines } = price(p.plan, plan, b);
  let a: Analysis | undefined, reviews: Review[] | undefined;
  const analysis = () => (a ??= analyse(plan, b));
  const reviewed = () => (reviews ??= planReviews(contextOf(p), taken, plan, analysis()));
  const run: Record<CheckId, () => Reading> = {
    fits: () => readFits(p, taken, plan),
    lane: () => readLanes(plan, b),
    tents: () => readTents(plan, b),
    exits: () => readExits(plan, analysis(), b),
    seats: () => readSeats(plan, analysis(), b),
    wheelchair: () => readWheelchair(plan, analysis(), b),
    budget: () => ({
      value: usd(cost), limit: `${usd(b.contingency)} available`, marks: [], bad: cost > b.contingency ? [`${usd(cost - b.contingency)} more than the contingency holds.`] : [],
      fine: `${usd(b.contingency - cost)} stays in the contingency.`,
    }),
    reviews: () => readReviews(reviewed(), b),
  };
  const done = new Map<CheckId, Check>();
  for (const id of RUN_ORDER) {
    const { bad, fine, ...rest } = run[id]();
    done.set(id, { ...rest, id, label: LABEL[id], ok: !bad.length, notes: bad.length ? some(bad) : [fine] });
    if (bad.length && opts.stopAtFirst) break;
  }
  const checks = CHECK_ORDER.flatMap((id) => done.get(id) ?? []);
  const ok = checks.every((c) => c.ok);
  const empty: Analysis = { views: [], installed: 0, clear: 0, spaces: 0, load: 0, gates: [] };
  return { ids: taken.map((r) => r.id), plan, checks, ok, cost, costLines: lines, analysis: opts.stopAtFirst ? a ?? empty : analysis(), reviews: opts.stopAtFirst ? reviews ?? [] : reviewed() };
}
