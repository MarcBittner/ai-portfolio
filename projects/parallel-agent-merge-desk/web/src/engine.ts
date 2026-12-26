import { structuredPatch } from "diff";
import { diff3Merge } from "node-diff3";
import { transform } from "sucrase";
import type { Branch, Clash, Fault, Files, Plan, Proof, Red, Reply, Run, Survey, Verdict, Workspace } from "./types.ts";

export const MAX_BRANCHES = 10;
export const RULES = "rules.ts";
const TEAM = "team";

export const bits = (mask: number): number[] => {
  const out = [];
  for (let i = 0; mask >> i; i++) if (mask & (1 << i)) out.push(i);
  return out;
};
const within = (small: number, big: number) => (small & ~big) === 0;

/** Merges the branches one after another, each against the shared code they all started from, as git does. */
export function merge(base: Files, branches: Branch[]): { files: Files; conflict: { file: string; branch: Branch } | null } {
  const files: Record<string, string | null> = { ...base };
  for (const branch of branches) {
    for (const [file, theirs] of Object.entries(branch.files)) {
      const old = base[file] ?? null, ours = files[file] ?? null;
      if (ours === theirs || theirs === old) continue;
      if (ours === old) { files[file] = theirs; continue; }
      if (ours === null || theirs === null || old === null) return { files: {}, conflict: { file, branch } };
      const parts = diff3Merge(ours.split("\n"), old.split("\n"), theirs.split("\n"));
      if (parts.some((p) => p.conflict)) return { files: {}, conflict: { file, branch } };
      files[file] = parts.flatMap((p) => p.ok ?? []).join("\n");
    }
  }
  return { files: Object.fromEntries(Object.entries(files).filter((e): e is [string, string] => e[1] !== null)), conflict: null };
}

const compiled = new Map<string, string | Error>();
function compile(file: string, source: string): string {
  const key = file + "\0" + source;
  let js = compiled.get(key);
  if (js === undefined) {
    try {
      js = transform(source, { transforms: ["typescript", "imports"], filePath: file, production: true }).code;
    } catch (e) {
      js = new Error(`${file} cannot be read: ${(e as Error).message.replace(/^Error transforming [^:]*: /, "")}`);
    }
    compiled.set(key, js);
  }
  if (js instanceof Error) throw js;
  return js;
}

function resolve(from: string, name: string, files: Files): string {
  if (!name.startsWith(".")) throw new Error(`${from} asks for the package "${name}". Only the files listed here can be used.`);
  const path = from.split("/").slice(0, -1);
  for (const step of name.split("/")) {
    if (step === "..") path.pop();
    else if (step !== ".") path.push(step);
  }
  const at = path.join("/");
  const hit = [at, `${at}.ts`, at.replace(/\.js$/, ".ts"), `${at}/index.ts`].find((p) => Object.hasOwn(files, p));
  if (!hit) throw new Error(`${from} asks for ${name}, and there is no such file.`);
  return hit;
}

const say = (e: unknown) => String(e instanceof Error ? e.message : e).slice(0, 400);

/** Runs one file of checks against a set of files. Each file of checks gets fresh modules. */
function runChecks(files: Files, source: string, at: string, owner: string): Run & { starts: boolean } {
  const reds: Red[] = [], checks: [string, () => unknown][] = [], loaded = new Map<string, { exports: unknown }>();
  const fail = (why: string) => { throw new Error(why); };
  const same = (got: unknown, wanted: unknown, what = "value") => {
    const a = JSON.stringify(got), b = JSON.stringify(wanted);
    if (a !== b) fail(`${what}: should be ${b}, is ${a}`);
  };
  const check = (name: string, run: () => unknown) => { checks.push([String(name).slice(0, 200), run]); };
  const load = (file: string, text: string): unknown => {
    const before = loaded.get(file);
    if (before) return before.exports;
    const module = { exports: {} as unknown };
    loaded.set(file, module);
    const js = compile(file, text);
    const need = (name: string) => { const hit = resolve(file, name, files); return load(hit, files[hit]); };
    new Function("require", "module", "exports", "check", "same", "fail", js)(need, module, module.exports, check, same, fail);
    return module.exports;
  };
  try {
    load(at, source);
  } catch (e) {
    return { reds: [{ check: `The checks in ${at} cannot start`, owner, why: say(e) }], total: Math.max(1, checks.length), starts: false };
  }
  for (const [name, run] of checks) {
    try {
      const answer = run();
      if (answer instanceof Promise) { answer.catch(() => {}); fail("This check is async. Only checks that finish at once can be run here."); }
    } catch (e) {
      reds.push({ check: name, owner, why: say(e) });
    }
  }
  return { reds, total: checks.length, starts: true };
}

export function run(ws: Workspace, branches: Branch[]): Run {
  const { files, conflict } = merge(ws.base, branches);
  if (conflict) {
    return { total: 1, reds: [{ check: "The branches merge without a conflict", owner: "git", why: `${conflict.file} is changed in the same place.` }] };
  }
  const all = [runChecks(files, ws.rules, RULES, TEAM), ...branches.map((b) => runChecks(files, b.checks, `checks of ${b.name}`, b.id))];
  return { reds: all.flatMap((r) => r.reds), total: all.reduce((n, r) => n + r.total, 0) };
}

/** How many of the branch's own checks are red on the shared code. If none is, green says nothing about the branch. */
function proof(ws: Workspace, b: Branch): Proof {
  const without = runChecks(ws.base, b.checks, `checks of ${b.name}`, b.id);
  return { red: without.reds.length, all: without.total, starts: without.starts };
}

function alone(ws: Workspace, b: Branch): { fault: Fault | null; proof: Proof } {
  const { reds } = run(ws, [b]), p = proof(ws, b);
  return { proof: p, fault: reds.length ? { kind: "red", reds } : p.red ? null : { kind: "proof", checks: p.all } };
}

export function changedLines(ws: Workspace, b: Branch): number {
  return patches(ws, b).reduce((n, p) => n + p.lines.filter((l) => /^[+-]/.test(l)).length, 0);
}

export function patches(ws: Workspace, b: Branch): { file: string; lines: string[] }[] {
  return Object.entries(b.files).map(([file, text]) => ({
    file,
    lines: structuredPatch(file, file, ws.base[file] ?? "", text ?? "", "", "", { context: 2 }).hunks
      .flatMap((h, i) => (i ? ["…", ...h.lines] : h.lines)).filter((l) => !l.startsWith("\\")),
  })).filter((p) => p.lines.length);
}

/** Runs each combination of the branches that are fine alone. Nothing about a combination is inferred from a smaller one. */
export function survey(ws: Workspace, progress: (done: number, all: number, mask: number) => void = () => {}): Survey {
  if (ws.branches.length > MAX_BRANCHES) throw new Error(`At most ${MAX_BRANCHES} branches, because each combination is run.`);
  const base = run(ws, []);
  const single = base.reds.length ? [] : ws.branches.map((b, i) => {
    progress(0, 1 << ws.branches.length, 1 << i);
    return alone(ws, b);
  });
  const faults = single.map((s) => s.fault);
  const able = faults.reduce((m, f, i) => (f ? m : m | (1 << i)), 0);
  const runs = new Map<number, Run>();
  const masks = base.reds.length ? [] : Array.from({ length: 1 << ws.branches.length }, (_, m) => m).filter((m) => within(m, able));
  masks.forEach((mask, n) => {
    progress(n, masks.length, mask);
    runs.set(mask, run(ws, bits(mask).map((i) => ws.branches[i])));
  });
  const sound = ws.branches.filter((_, i) => faults[i]?.kind !== "red");
  const queue = base.reds.length ? 0 : ws.branches.reduce((mask, _, i) => {
    const next = mask | (1 << i);
    return (runs.get(next) ?? run(ws, bits(next).map((n) => ws.branches[n]))).reds.length ? mask : next;
  }, 0);
  return { together: base.reds.length ? base : run(ws, sound), queue, baseReds: base.reds, faults, proofs: single.map((s) => s.proof), runs, clashes: findClashes(runs), lines: ws.branches.map((b) => changedLines(ws, b)) };
}

/** The smallest sets in which a check goes red. Kept per check, so one clash cannot hide another. */
function findClashes(runs: Map<number, Run>): Clash[] {
  const seen = new Map<string, number[]>(), out = new Map<number, Red[]>();
  const bySize = [...runs.keys()].sort((a, b) => bits(a).length - bits(b).length || a - b);
  for (const mask of bySize) {
    for (const red of runs.get(mask)!.reds) {
      // A set git cannot merge is reported once; which file comes first depends on the set.
      const key = red.owner + "\0" + red.check;
      const smaller = seen.get(key) ?? [];
      if (smaller.some((m) => within(m, mask))) continue;
      seen.set(key, [...smaller, mask]);
      out.set(mask, [...(out.get(mask) ?? []), red]);
    }
  }
  return [...out].map(([mask, reds]) => ({ mask, reds }));
}

export function makePlan(ws: Workspace, s: Survey, must: number): Plan {
  let best: number[] = [], size = -1;
  for (const [mask, r] of s.runs) {
    const n = bits(mask).length;
    if (r.reds.length || !within(must, mask) || n < size) continue;
    if (n > size) { best = []; size = n; }
    best.push(mask);
  }
  const read = (mask: number) => bits(mask).reduce((sum, i) => sum + s.lines[i], 0);
  if (!best.length) return { possible: false, mask: 0, equal: 0, read: 0, order: [] };
  best.sort((a, b) => read(a) - read(b) || a - b);
  return { possible: true, mask: best[0], equal: best.length, read: read(best[0]), order: mergeOrder(s, best[0]) };
}

/** An order in which the shared code is green after each single merge, or null when only the whole set is. */
function mergeOrder(s: Survey, target: number): number[] | null {
  const dead = new Set<number>();
  const walk = (mask: number): number[] | null => {
    if (mask === target) return [];
    if (dead.has(mask)) return null;
    for (const i of bits(target & ~mask)) {
      if (s.runs.get(mask | (1 << i))!.reds.length) continue;
      const rest = walk(mask | (1 << i));
      if (rest) return [i, ...rest];
    }
    dead.add(mask);
    return null;
  };
  return walk(0);
}

/** Judges what an agent sends back: alone, with the branches that are going, and with each group its order names. */
export function tryReply(ws: Workspace, id: string, reply: Reply, going: number, named: number[] = []): Verdict {
  const i = ws.branches.findIndex((b) => b.id === id), old = ws.branches[i];
  const no = (reason: string, reds: Red[] = []): Verdict => ({ ok: false, reason, reds });
  if (Object.keys(reply.files).some((f) => f.replace(/^.*\//, "") === RULES)) return no(`It changes ${RULES}. The team's rules are not the agent's to change.`);
  const fault = alone(ws, old).fault;
  if (reply.checks !== undefined && reply.checks !== old.checks && fault?.kind !== "proof") return no("It changes its own checks. That is only allowed when they proved nothing.");
  const branch: Branch = { ...old, files: { ...old.files, ...reply.files }, checks: reply.checks ?? old.checks, version: old.version + 1 };
  const now = alone(ws, branch).fault;
  if (now?.kind === "red") return no(now.reds[0].owner === id ? "Its own ticket no longer holds." : "It is red before any other branch is merged.", now.reds);
  if (now?.kind === "proof") return no("Its checks still pass without the change, so they prove nothing.");
  const beside = (mask: number) => run(ws, bits(mask | (1 << i)).map((n) => (n === i ? branch : ws.branches[n]))).reds;
  const reds = beside(going);
  if (reds.length) return no("It is still red together with the branches that are going.", reds);
  for (const mask of named) {
    const left = beside(mask);
    if (left.length) return no("It is still red together with the branches the order names.", left);
  }
  return { ok: true, branch };
}
