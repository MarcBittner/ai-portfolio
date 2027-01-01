import type { Checked, Pair, Quick, Target, Tree } from "./types";

export const MAX_FILES = 60;
export const MAX_BYTES = 256_000;
export const ENV = "machine variables";

const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export function cacheSays(targets: Quick[]) {
  const red = targets.filter((t) => t.served.status !== "ok").length;
  const hits = targets.filter((t) => t.cached).length;
  return {
    word: red ? "Red" : "Green",
    good: !red,
    line: `${targets.length - red} of ${targets.length} passed. ${hits} came from the cache, ${targets.length - hits} ran.`,
  };
}

export function realSays({ targets, counts, safe_to_merge }: Checked) {
  const fails = targets.filter((t) => t.real.status === "failed" || (t.verdict === "unstable" && t.again.status === "failed"));
  const old = targets.filter((t) => t.verdict === "wrong" && t.real.status === "ok").length;
  const word = safe_to_merge ? "Green" : fails.length ? "Red" : old ? "Old results served" : "No verdict";
  const parts = [
    fails.length ? `${plural(fails.length, "target")} failed: ${fails.map((t) => t.name).join(", ")}` : "",
    old ? `${plural(old, "more result")} from the cache ${old === 1 ? "is" : "are"} out of date` : "",
    counts.blocked ? `${plural(counts.blocked, "target")} could not start` : "",
    counts.stopped ? `${plural(counts.stopped, "target")} hit a limit` : "",
  ].filter(Boolean);
  const line = parts.length ? parts.join(". ") + "." : `${targets.length} of ${targets.length} passed.`;
  return { word, good: safe_to_merge, line: old && !fails.length ? line.replace(" more", "") : line };
}

export function advice({ safe_to_merge, hidden_failures, counts }: Checked): string {
  if (hidden_failures.length) return "Do not merge on this green.";
  if (counts.wrong) return "Do not merge on this green. It describes an older version of the code.";
  if (!safe_to_merge) return counts.stopped ? "No decision yet. A run hit a limit." : "Do not merge. The real run has a failure.";
  const out = counts.hold + counts.unstable;
  return out ? `This change can merge. ${plural(out, "result")} must stay out of the shared cache.` : "This change can merge, and the cache may keep the results.";
}

export function mayKeep(t: Target): { text: string; tone: "good" | "warn" | "bad" } {
  switch (t.verdict) {
    case "share": return { text: "Yes", tone: "good" };
    case "hold": return { text: t.cached ? "Not yet: right by luck" : "Not yet: key is incomplete", tone: "warn" };
    case "unstable": return { text: t.compared === "two runs" ? "No: two runs differ" : "No: main's run differs", tone: "warn" };
    case "wrong": return { text: "No: wrong answer served", tone: "bad" };
    case "failed": return { text: "Not stored: it fails", tone: "bad" };
    case "blocked": return { text: "Did not run", tone: "bad" };
    case "stopped": return { text: "No verdict", tone: "warn" };
  }
}

export function realCell(t: Target): string {
  if (t.verdict === "unstable" && t.compared !== "two runs") return "different output";
  if (t.verdict === "unstable") return t.real.status === t.again.status ? "two outputs" : "one pass, one failure";
  if (t.real.status === "ok") return t.verdict === "wrong" ? "different output" : "passed";
  return { failed: "failed", stopped: "stopped", blocked: "not run" }[t.real.status];
}

export type Step =
  | { kind: "declare"; add: Record<string, [string, string][]> }
  | { kind: "restore"; target: string; files: string[] }
  | { kind: "open"; target: string; file: string; hint: string }
  | { kind: "none" };

export function nextStep({ targets }: Checked, pair: Pair): Step {
  const open = targets.filter((t) => t.add.length);
  if (open.length) return { kind: "declare", add: Object.fromEntries(open.map((t) => [t.name, t.add])) };
  for (const t of targets.filter((t) => t.real.status === "failed")) {
    const files = t.reads.filter((r) => r.kind === "file" && r.changed && r.name in pair.main.files).map((r) => r.name);
    return files.length ? { kind: "restore", target: t.name, files } : { kind: "open", target: t.name, file: t.run, hint: t.real.message };
  }
  const shaky = targets.find((t) => t.verdict === "unstable");
  if (shaky) return { kind: "open", target: shaky.name, file: shaky.run, hint: cure(shaky.unstable_because) };
  return { kind: "none" };
}

export function cure(causes: string[]): string {
  const say: Record<string, string> = {
    clock: "Take the time from a declared file or variable, or stamp it at release, outside the cached step.",
    order: "Sort the set before writing it.",
    earlier: "Look for a time or a random choice in the script, and take it from a declared input.",
    chance: "Use a fixed seed, or move the random part out of the cached step.",
  };
  return causes.map((c) => say[c] ?? "Remove the clock, and sort sets before writing them.").join(" ");
}

export function changes({ main, change }: Pair): { name: string; how: string }[] {
  const names = [...new Set([...Object.keys(main.files), ...Object.keys(change.files)])].sort();
  const files = names
    .filter((n) => main.files[n] !== change.files[n])
    .map((n) => ({ name: n, how: !(n in main.files) ? "new" : !(n in change.files) ? "deleted" : "edited" }));
  return envText(main) === envText(change) ? files : [...files, { name: ENV, how: "edited" }];
}

export const envText = (t: Tree) => Object.entries(t.env).map(([k, v]) => `${k}=${v}`).sort().join("\n");

export function parseEnv(text: string): Record<string, string> {
  const pairs = text.split("\n").filter((l) => l.trim()).map((l) => l.split(/=(.*)/s));
  return Object.fromEntries(pairs.filter(([k]) => k.trim()).map(([k, v]) => [k.trim(), v ?? ""]));
}

export function addedLines(before: string, after: string): string[] {
  const old = before.split("\n");
  const left = new Map<string, number>();
  old.forEach((l) => left.set(l, (left.get(l) ?? 0) + 1));
  return after.split("\n").filter((l) => {
    const n = left.get(l) ?? 0;
    if (n) left.set(l, n - 1);
    return !n;
  }).map((l) => l.trim().replace(/,$/, ""));
}

export function pathProblem(path: string, tree: Tree): string | null {
  if (!path.trim()) return "Write a path first, for example config/new.json.";
  if (path.startsWith("/") || path.endsWith("/") || path.split("/").some((p) => !p || p === "." || p === "..")) return "Write a path inside the workspace, for example config/new.json.";
  if (path.length > 200) return "This path is too long.";
  if (path in tree.files) return `${path} is already there.`;
  const names = Object.keys(tree.files);
  if (names.some((n) => n.startsWith(path + "/") || path.startsWith(n + "/"))) return `${path} would be a file and a folder at once.`;
  if (names.length >= MAX_FILES) return `At most ${MAX_FILES} files fit here.`;
  return null;
}

/** Is this stored value a set of files, or something an older page or an extension left behind? */
export function isTree(x: unknown): x is Tree {
  const words = (o: unknown) => !!o && typeof o === "object" && Object.values(o).every((v) => typeof v === "string");
  return !!x && words((x as Tree).files) && words((x as Tree).env);
}
