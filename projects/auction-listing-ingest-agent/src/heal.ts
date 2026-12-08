import { mapAll } from "./canon";
import { getPath, leafPaths, parseNum } from "./feed";
import { applyTransform } from "./canon";
import {
  ALLOWED_TRANSFORMS, Canon, Evidence, FieldMap, FieldProposal, Listing, Mapping, Proposal, RawRecord, Transform,
} from "./types";

export type Ask = (system: string, user: string) => Promise<{ text: string; tier: string; label: string }>;

const SYN: Record<Canon, string[]> = {
  lot_id: ["lot", "stock", "ref", "listing"],
  chassis_id: ["vin", "chassis", "frame", "serial"],
  title: ["title", "description", "desc", "name", "vehicle", "headline", "details"],
  year: ["year", "yr"],
  make: ["make", "mk", "brand", "marque", "manufacturer"],
  model: ["model", "mdl"],
  trim: ["trim", "variant", "series", "edition"],
  price: ["price", "bid", "hammer", "asking", "sold", "amount", "cost", "usd", "gbp", "eur", "value"],
  mileage: ["mileage", "miles", "odometer", "odo", "km", "kms", "kilometers", "kilometres", "mi"],
  location: ["city", "location", "loc", "where", "place", "town"],
  url: ["url", "link", "href", "permalink"],
};

export const TARGET_HELP: Record<Canon, string> = {
  lot_id: "lot or stock number", chassis_id: "VIN or chassis number", title: "one text with year, make, model",
  year: "model year", make: "manufacturer", model: "model name", trim: "trim or variant",
  price: "final price the car sold for or is offered at", mileage: "odometer reading", location: "city and state", url: "listing link",
};

const HINT: Partial<Record<Canon, string>> = {
  price: "A reserve or an estimate is only the minimum or a guess, not the price.",
};

const REQUIRED: Canon[] = ["price", "mileage", "url"];
const KNOWN_MAKES = /^(porsche|jaguar|ford|chevrolet|chevy|ferrari|lamborghini|volkswagen|vw|bmw|delorean|mercedes(-benz)?|aston martin|alfa romeo|austin[- ]healey)$/i;

const tokens = (path: string) =>
  path.replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);

function nameScore(target: Canon, path: string): number {
  const ts = tokens(path);
  return SYN[target].some((s) => ts.includes(s)) ? 0.5 : 0;
}

function sampleValues(records: RawRecord[], path: string): unknown[] {
  return records.map((r) => getPath(r, path)).filter((v) => v !== undefined && v !== null && String(v).trim() !== "");
}

const frac = (vals: unknown[], pred: (v: unknown) => boolean) =>
  vals.length ? vals.filter(pred).length / vals.length : 0;

const isYearLike = (v: unknown) => { const n = parseNum(v); return n !== null && Number.isInteger(n) && n >= 1885 && n <= 2030 && /^\d{4}$/.test(String(v).trim()); };

export function shape(target: Canon, vals: unknown[]): { compat: boolean; score: number } {
  if (!vals.length) return { compat: false, score: 0 };
  const s = (v: unknown) => String(v).trim();
  const numeric = frac(vals, (v) => parseNum(v) !== null) >= 0.9 && typeof vals[0] !== "object";
  const yearish = frac(vals, isYearLike) >= 0.9;
  switch (target) {
    case "url": { const ok = frac(vals, (v) => /^https?:\/\//.test(s(v))) >= 0.9; return { compat: ok, score: ok ? 0.5 : 0 }; }
    case "chassis_id": {
      const ok = frac(vals, (v) => /^[A-Za-z0-9]{8,20}$/.test(s(v)) && /\d/.test(s(v))) >= 0.85;
      return { compat: ok, score: ok ? 0.5 : 0 };
    }
    case "year": return { compat: yearish, score: yearish ? 0.5 : 0 };
    case "title": { const ok = frac(vals, (v) => /^\d{4}\s+[A-Za-z]/.test(s(v))) >= 0.9; return { compat: ok, score: ok ? 0.5 : 0 }; }
    case "price": { const ok = numeric && !yearish && frac(vals, (v) => (parseNum(v) as number) >= 500) >= 0.9; return { compat: ok, score: ok ? 0.25 : 0 }; }
    case "mileage": { const ok = numeric && !yearish && frac(vals, (v) => (parseNum(v) as number) <= 600000) >= 0.9; return { compat: ok, score: ok ? 0.25 : 0 }; }
    case "location": { const strong = frac(vals, (v) => /,\s*[A-Z]{2}$/.test(s(v))) >= 0.9; return { compat: !numeric && !/^https?:/.test(s(vals[0])), score: strong ? 0.5 : 0.1 }; }
    case "lot_id": { const strong = frac(vals, (v) => /^[A-Za-z]{1,4}-?\d{2,8}$/.test(s(v))) >= 0.9; return { compat: !/^https?:/.test(s(vals[0])), score: strong ? 0.3 : 0.1 }; }
    case "make": { const strong = frac(vals, (v) => KNOWN_MAKES.test(s(v))) >= 0.8; return { compat: !yearish, score: strong ? 0.5 : 0.1 }; }
    default: return { compat: !yearish && !/^https?:/.test(s(vals[0])), score: 0.1 };
  }
}

function inferTransform(target: Canon, path: string, vals: unknown[]): Transform {
  const ts = tokens(path);
  const symbols = vals.map(String).join("");
  if (target === "mileage" && ts.some((t) => ["km", "kms", "kilometers", "kilometres"].includes(t))) return "km_to_mi";
  if (target === "price") {
    if (ts.includes("gbp") || symbols.includes("£")) return "gbp_to_usd";
    if (ts.includes("eur") || ts.includes("euro") || symbols.includes("€")) return "eur_to_usd";
  }
  return "identity";
}

interface Agreement { overlap: number; agree: number }

function agreement(
  target: "price" | "mileage", f: FieldMap, chassisPath: string | undefined, records: RawRecord[], others: Listing[],
): Agreement {
  if (!chassisPath) return { overlap: 0, agree: 0 };
  const byChassis = new Map(others.filter((o) => o.chassis_id).map((o) => [o.chassis_id, o]));
  let overlap = 0, agree = 0;
  for (const r of records) {
    const c = String(getPath(r, chassisPath) ?? "").trim().toUpperCase();
    const o = c ? byChassis.get(c) : undefined;
    const n = parseNum(getPath(r, f.path));
    if (!o || n === null) continue;
    overlap++;
    const mine = applyTransform(f.transform, n);
    const theirs = target === "price" ? o.price_usd : o.mileage_mi;
    const tol = target === "price" ? 0.05 : 0.04;
    if (Math.abs(mine - theirs) / Math.max(theirs, 1) <= tol) agree++;
  }
  return { overlap, agree };
}

const ok = (a: Agreement) => a.overlap >= 2 && a.agree / a.overlap >= 0.8;

function transformsFor(t: "price" | "mileage"): Transform[] { return ALLOWED_TRANSFORMS[t]; }

export interface HealInput {
  records: RawRecord[];
  current: Mapping;
  others: Listing[];
  ask?: Ask;
}

export async function heal(input: HealInput): Promise<Omit<Proposal, "id" | "feed">> {
  const { records, current, others } = input;
  const leaves = leafPaths(records);
  const samples = new Map(leaves.map((l) => [l, sampleValues(records, l)]));
  const next: Mapping = {};
  const fields: FieldProposal[] = [];
  const reasons: string[] = [];
  const used = new Set<string>();
  const open: Canon[] = [];

  for (const [t, f] of Object.entries(current) as [Canon, FieldMap][]) {
    const vals = samples.get(f.path);
    if (vals && shape(t, vals).compat) { next[t] = f; used.add(f.path); } else open.push(t);
  }
  if (open.some((t) => ["year", "make", "model"].includes(t)) && !current.title) open.push("title");
  if (open.includes("title") && current.title) {
    for (const t of ["year", "make", "model", "trim"] as const) if (!open.includes(t)) open.push(t);
  }
  const candidates = () => leaves.filter((l) => !used.has(l));
  const assign = (t: Canon, path: string, transform: Transform, evidence: Evidence, note: string) => {
    const f = { path, transform };
    next[t] = f; used.add(path);
    fields.push({ target: t, from: current[t] ?? null, to: f, evidence, note, sample: (samples.get(path) ?? []).slice(0, 3).map(String).join(" | ") });
    open.splice(open.indexOf(t), 1);
  };

  const scored = () => {
    const rows: { t: Canon; l: string; s: number }[] = [];
    for (const t of open) for (const l of candidates()) {
      const sh = shape(t, samples.get(l) ?? []);
      if (sh.compat) rows.push({ t, l, s: nameScore(t, l) + sh.score });
    }
    return rows.sort((a, b) => b.s - a.s);
  };
  for (let guard = 0; guard < 30; guard++) {
    const rows = scored();
    const top = rows.find((r) => {
      if (r.s < 0.5) return false;
      const rival = rows.find((o) => o !== r && ((o.t === r.t && o.l !== r.l) || (o.l === r.l && o.t !== r.t)));
      return !rival || r.s - rival.s >= 0.15;
    });
    if (!top) break;
    const tf = top.t === "price" || top.t === "mileage" ? inferTransform(top.t, top.l, samples.get(top.l) ?? []) : "identity";
    assign(top.t, top.l, tf, "name+shape", `field name and values fit ${TARGET_HELP[top.t]}`);
  }

  const model: Proposal["model"] = { asked: false, tier: "", label: "", accepted: [], rejected: [] };
  const chassisPath = next.chassis_id?.path;

  const numericOpen = () => open.filter((t): t is "price" | "mileage" => t === "price" || t === "mileage");
  const tryOracle = () => {
    const targets = numericOpen();
    if (!targets.length || !chassisPath) return;
    const pool = candidates().filter((l) => targets.some((t) => shape(t, samples.get(l) ?? []).compat));
    const combos: { t: "price" | "mileage"; l: string; tf: Transform; a: Agreement }[] = [];
    for (const t of targets) for (const l of pool) for (const tf of transformsFor(t)) {
      const a = agreement(t, { path: l, transform: tf }, chassisPath, records, others);
      if (ok(a)) combos.push({ t, l, tf, a });
    }
    for (const t of targets) {
      const mine = combos.filter((c) => c.t === t).sort((x, y) => y.a.agree - x.a.agree);
      const win = mine[0];
      if (!win || used.has(win.l)) continue;
      const rival = mine.find((c) => c !== win && (c.l !== win.l || c.tf !== win.tf));
      if (rival && rival.a.agree >= win.a.agree) continue;
      assign(t, win.l, win.tf, "cross-feed", `${win.a.agree} of ${win.a.overlap} vehicles also listed in other feeds match after ${win.tf}`);
    }
  };
  tryOracle();

  if (input.ask) {
    for (const t of [...open].slice(0, 4)) {
      const cand = candidates().filter((l) => shape(t, samples.get(l) ?? []).compat);
      if (cand.length < 2 || cand.length > 8) continue;
      const user = [
        `Which source field holds the ${TARGET_HELP[t]}? ${HINT[t] ?? ""} Answer with the field name only.`,
        "Source fields with their first values:",
        ...cand.map((l) => `- ${l}: ${(samples.get(l) ?? []).slice(0, 3).map(String).join(" | ")}`),
      ].join("\n");
      model.asked = true;
      try {
        const r = await input.ask("You map vehicle listing feed fields. Reply with one source field name and nothing else.", user);
        model.tier = r.tier; model.label = r.label;
        const answer = r.text.trim().replace(/^[\s`'"*-]+|[\s`'".*]+$/g, "");
        const src = cand.find((l) => l === answer);
        if (!src) { model.rejected.push(`${t}: "${answer.slice(0, 40)}" is not one of the candidate fields`); continue; }
        const tf = t === "price" || t === "mileage" ? inferTransform(t, src, samples.get(src) ?? []) : "identity";
        assign(t, src, tf, "model", "proposed by the model; code only checked that the values fit");
        model.accepted.push(`${src}=${t}`);
      } catch (e) {
        model.error = e instanceof Error ? e.message : String(e);
        break;
      }
    }
  }

  for (const t of ["price", "mileage"] as const) {
    const f = next[t];
    if (!f || !chassisPath) continue;
    const a = agreement(t, f, chassisPath, records, others);
    if (a.overlap < 2 || ok(a)) {
      if (a.overlap >= 2 && !fields.some((x) => x.target === t)) {
        fields.push({ target: t, from: current[t] ?? null, to: f, evidence: "retained", note: `${a.agree} of ${a.overlap} overlapping vehicles agree with other feeds` });
      }
      continue;
    }
    const alt = transformsFor(t).map((tf) => ({ tf, a: agreement(t, { path: f.path, transform: tf }, chassisPath, records, others) })).filter((x) => ok(x.a));
    if (alt.length === 1) {
      const fixed = { path: f.path, transform: alt[0].tf };
      next[t] = fixed;
      const i = fields.findIndex((x) => x.target === t);
      const note = `values disagreed with other feeds as ${f.transform}; ${alt[0].a.agree} of ${alt[0].a.overlap} match after ${alt[0].tf}`;
      if (i >= 0) fields[i] = { ...fields[i], to: fixed, evidence: "cross-feed", note };
      else fields.push({ target: t, from: current[t] ?? null, to: fixed, evidence: "cross-feed", note });
    } else {
      reasons.push(`${t}: values still disagree with other feeds (${a.agree} of ${a.overlap}); needs a human look`);
    }
  }

  if (next.title) for (const t of ["year", "make", "model", "trim"] as const) {
    const i = open.indexOf(t);
    if (i >= 0) { open.splice(i, 1); delete next[t]; }
  }
  if (!next.title && next.year && next.make && next.model) {
    const i = open.indexOf("title");
    if (i >= 0) open.splice(i, 1);
  }
  const unresolved = open.filter((t) => t !== "title");
  const missingRequired = [
    ...REQUIRED.filter((t) => !next[t]),
    ...(!next.title && !(next.year && next.make && next.model) ? (["title"] as Canon[]) : []),
  ];
  for (const t of missingRequired) reasons.push(`no source field found for ${t === "title" ? "year/make/model" : t}`);
  for (const t of unresolved.filter((x) => !missingRequired.includes(x))) delete next[t];

  const mapped = mapAll("venue-c", records, next);
  const replay = { total: records.length, valid: mapped.listings.length };
  if (replay.valid / Math.max(replay.total, 1) < 0.9) reasons.push(`replay: only ${replay.valid} of ${replay.total} records pass validation`);

  const hard = missingRequired.length > 0 || replay.valid / Math.max(replay.total, 1) < 0.9;
  const soft = fields.some((f) => f.evidence === "model") || reasons.length > 0;
  return {
    status: hard ? "abstain" : soft ? "needs_review" : "ready",
    fields, unresolved, mapping: next, replay, model, reasons,
  };
}
