import { merge3 } from "./merge.js";
import type { Change, Files, Repo } from "./repo.js";

export type State = "clean" | "present" | "conflict" | "broken" | "resolved";

export interface Pick {
  change: Change;
  target: string;
  state: State;
  conflicted: Record<string, string>;
  missing: string[];
  needs: number[];
  review: string[];
}

export interface Branch {
  target: string;
  picks: Pick[];
  files: Files;
}

/** Keyed by `${target}|${pr}|${path}`: the file as a person settled it. */
export type Resolutions = Record<string, string>;

/** Relative TypeScript imports that no file in the tree provides. */
export function brokenImports(files: Files): string[] {
  const out: string[] = [];
  for (const [path, text] of Object.entries(files)) {
    if (!path.endsWith(".ts")) continue;
    for (const m of text.matchAll(/^import \{([^}]+)\} from "\.\/([\w-]+)";/gm)) {
      const from = path.replace(/[^/]+$/, `${m[2]}.ts`);
      for (const name of m[1].split(",").map((s) => s.trim())) {
        if (!new RegExp(`^export (async )?(function|const|class) ${name}\\b`, "m").test(files[from] ?? ""))
          out.push(`${path} imports ${name} from ${from}, which this branch does not have`);
      }
    }
  }
  return out;
}

export function reviewNotes(path: string, before: string, after: string): string[] {
  if (!path.startsWith(".github/workflows/") || before === after) return [];
  const notes = [`${path}: changes a workflow, so the bot needs the "workflows" permission and a person has to approve`];
  if (/^\s*permissions:\s*write-all/m.test(after)) notes.push(`${path}: the token can write everything`);
  for (const m of after.matchAll(/uses:\s*([^\s@]+)@(\S+)/g))
    if (!/^[0-9a-f]{40}$/.test(m[2])) notes.push(`${path}: ${m[1]}@${m[2]} is a tag that can be moved, not a commit`);
  return notes;
}

function apply(files: Files, change: Change, target: string, resolutions: Resolutions) {
  const next = { ...files };
  const conflicted: Record<string, string> = {};
  const review: string[] = [];
  let resolved = false;
  let changed = false;
  for (const path of Object.keys(change.after)) {
    const ours = files[path] ?? "";
    const settled = resolutions[`${target}|${change.pr}|${path}`];
    const m = merge3(change.before[path] ?? "", ours, change.after[path], target, `#${change.pr}`);
    let text = m.text;
    if (m.conflicts && settled !== undefined && !/^(<<<<<<<|=======|>>>>>>>)/m.test(settled)) {
      text = settled;
      resolved = true;
    } else if (m.conflicts) {
      conflicted[path] = m.text;
      continue;
    }
    if (text !== ours) changed = true;
    next[path] = text;
    review.push(...reviewNotes(path, ours, text));
  }
  return { next, conflicted, review, resolved, changed };
}

/** The smallest set (one or two) of earlier changes that makes this pick merge and build. */
function prerequisites(repo: Repo, files: Files, change: Change, target: string, chosen: Set<number>): number[] {
  const earlier = repo.changes
    .slice(0, repo.changes.indexOf(change))
    .filter((c) => c.branch === change.branch && !chosen.has(c.pr));
  const sets = [...earlier.map((c) => [c]), ...earlier.flatMap((a, i) => earlier.slice(i + 1).map((b) => [a, b]))];
  const known = new Set(brokenImports(files));
  for (const set of sets) {
    let tree = files;
    let ok = true;
    for (const c of [...set, change]) {
      const r = apply(tree, c, target, {});
      if (Object.keys(r.conflicted).length || (c !== change && !r.changed)) ok = false;
      tree = r.next;
    }
    if (ok && brokenImports(tree).every((x) => known.has(x))) return set.map((c) => c.pr);
  }
  return [];
}

export function plan(repo: Repo, prs: number[], targets: string[], resolutions: Resolutions = {}): Branch[] {
  const chosen = new Set(prs);
  const picked = repo.changes.filter((c) => chosen.has(c.pr));
  return targets.map((target) => {
    let files = { ...repo.branches[target] };
    const picks: Pick[] = [];
    for (const change of picked) {
      if (change.branch === target) continue;
      const before = new Set(brokenImports(files));
      const r = apply(files, change, target, resolutions);
      const conflict = Object.keys(r.conflicted).length > 0;
      const missing = conflict ? [] : brokenImports(r.next).filter((x) => !before.has(x));
      const state: State = conflict ? "conflict" : !r.changed ? "present" : missing.length ? "broken" : r.resolved ? "resolved" : "clean";
      const needs = state === "conflict" || state === "broken" ? prerequisites(repo, files, change, target, chosen) : [];
      picks.push({ change, target, state, conflicted: r.conflicted, missing, needs, review: r.review });
      if (!conflict) files = r.next;
    }
    return { target, picks, files };
  });
}

export function script(branch: Branch): string {
  const picks = branch.picks.filter((p) => p.state !== "present");
  if (!picks.length) return `# ${branch.target}: nothing to port\n`;
  const name = `port/${branch.target.replace(/\//g, "-")}-${picks.map((p) => p.change.pr).join("-")}`;
  const out = ["#!/usr/bin/env bash", "set -euo pipefail", "git fetch origin", `git switch -c ${name} origin/${branch.target}`];
  for (const p of picks) {
    if (p.state === "conflict" || p.state === "broken") {
      out.push(`# STOPPED at #${p.change.pr}: ${p.state === "conflict" ? "conflict" : "would not build"}${p.needs.length ? `; add #${p.needs.join(" and #")} first` : ""}`);
      out.push("exit 1");
      return out.join("\n") + "\n";
    }
    if (p.state === "resolved") out.push(`# #${p.change.pr} stops on a conflict: put in your settled files, then git cherry-pick --continue`);
    out.push(`git cherry-pick -x ${p.change.sha}  # #${p.change.pr}`);
  }
  out.push(`git push -u origin ${name}`);
  out.push(`gh pr create --base ${branch.target} --title "Port ${picks.map((p) => "#" + p.change.pr).join(", ")} to ${branch.target}" --fill`);
  return out.join("\n") + "\n";
}
