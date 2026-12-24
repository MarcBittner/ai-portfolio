import { readFileSync, readdirSync, statSync } from "node:fs";
import { basename, join } from "node:path";
import { proveLesson } from "../proof/prove.ts";
import { BadLesson, readLessonText } from "../proof/text.ts";
import type { Report } from "../proof/types.ts";

const USAGE = `lesson-proof check <folder or file>... [--fail-on wrong|not-checked|never]
lesson-proof compare <before folder> <after folder> [--fail-on worse|never]

A lesson is a .json or .txt file. The report goes to standard output as JSON, a summary to standard error.
Exit code: 0 fine, 1 the --fail-on rule was met, 2 the command or a file could not be read.`;

class Usage extends Error {}
type Checked = { file: string; report: Report };

function filesIn(path: string): string[] {
  let s;
  try { s = statSync(path); } catch { throw new Usage(`${path} does not exist`); }
  if (!s.isDirectory()) return [path];
  const files = readdirSync(path).filter((f) => /\.(json|txt)$/.test(f)).sort().map((f) => join(path, f));
  if (!files.length) throw new Usage(`${path} holds no .json or .txt file`);
  return files;
}

const check = (path: string): Checked[] => filesIn(path).map((file) => {
  try {
    return { file, report: proveLesson(readLessonText(readFileSync(file, "utf8"))) };
  } catch (e) {
    if (e instanceof BadLesson) throw new Usage(`${file}: ${e.message}`);
    throw e;
  }
});

const total = (c: Checked[]) => {
  const sum = (k: "total" | "wrong" | "not_checked" | "words") => c.reduce((n, x) => n + x.report.counts[k], 0);
  return { lessons: c.length, lines: sum("total"), workedOut: sum("total") - sum("words") - sum("not_checked"), wrong: sum("wrong"), notChecked: sum("not_checked"), wordsOnly: sum("words") };
};
const byKind = (c: Checked[]) => {
  const out: Record<string, number> = {};
  for (const x of c) for (const l of x.report.lines) if (l.verdict === "wrong" && l.kind) out[l.kind] = (out[l.kind] ?? 0) + 1;
  return out;
};

function runCheck(paths: string[], failOn: string): number {
  if (!paths.length) throw new Usage("name a folder or a file");
  const t = performance.now();
  const all = paths.flatMap(check);
  const ms = performance.now() - t;
  const sum = total(all);
  const open = all.flatMap(({ file, report }) => report.lines.filter((l) => l.verdict === "wrong" || l.verdict === "not_checked").map((l) => ({ file, line: l.id, verdict: l.verdict, kind: l.kind, text: l.text, reason: l.reason })));
  for (const l of open) console.error(`${l.verdict === "wrong" ? "WRONG      " : "NOT CHECKED"} ${l.file} ${l.line}: ${l.text}\n            ${l.reason}`);
  console.error(`${sum.lessons} lessons, ${sum.lines} lines: ${sum.wrong} wrong, ${sum.notChecked} not checked, ${sum.wordsOnly} without a number (${Math.round(ms)} ms)`);
  console.log(JSON.stringify({ ...sum, wrongByKind: byKind(all), lessonsByVerdict: Object.fromEntries(["passed", "failed", "needs_person"].map((v) => [v, all.filter((x) => x.report.verdict === v).length])), findings: open }, null, 2));
  return (failOn !== "never" && sum.wrong > 0) || (failOn === "not-checked" && sum.notChecked > 0) ? 1 : 0;
}

function runCompare(paths: string[], failOn: string): number {
  if (paths.length !== 2) throw new Usage("name two folders");
  const [before, after] = paths.map(check) as [Checked[], Checked[]];
  const [a, b] = [total(before), total(after)];
  const [ka, kb] = [byKind(before), byKind(after)];
  const rate = (n: number, of: number) => (of ? Math.round((n / of) * 100_000) / 100 : 0);
  const row = (kind: string, x: number, y: number) => ({ kind, before: x, after: y, beforePer1000Lines: rate(x, a.lines), afterPer1000Lines: rate(y, b.lines) });
  const kinds = [...new Set([...Object.keys(ka), ...Object.keys(kb)])].sort().map((k) => row(k, ka[k] ?? 0, kb[k] ?? 0));
  const all = [row("all wrong lines", a.wrong, b.wrong), row("not checked", a.notChecked, b.notChecked)];
  const verdicts = new Map(before.map((x) => [basename(x.file), x.report.verdict]));
  const shared = after.filter((x) => verdicts.has(basename(x.file)));
  const changed = (good: boolean) => shared.filter((x) => (verdicts.get(basename(x.file)) === "passed") !== good && (x.report.verdict === "passed") === good).map((x) => basename(x.file));
  console.error(`${"per 1,000 lines".padEnd(18)}${"before".padStart(10)}${"after".padStart(10)}`);
  for (const r of [...kinds, ...all]) console.error(`${r.kind.padEnd(18)}${r.beforePer1000Lines.toFixed(2).padStart(10)}${r.afterPer1000Lines.toFixed(2).padStart(10)}`);
  console.log(JSON.stringify({ before: a, after: b, kinds, ...{ wrong: all[0], notChecked: all[1] }, nowPass: changed(true), nowFail: changed(false) }, null, 2));
  return failOn === "worse" && rate(b.wrong, b.lines) > rate(a.wrong, a.lines) ? 1 : 0;
}

function main(argv: string[]): number {
  const [command, ...rest] = argv;
  const i = rest.indexOf("--fail-on");
  const failOn = i >= 0 ? rest.splice(i, 2)[1] : command === "check" ? "wrong" : "never";
  const allowed = command === "check" ? ["wrong", "not-checked", "never"] : ["worse", "never"];
  if (command !== "check" && command !== "compare") throw new Usage("");
  if (!failOn || !allowed.includes(failOn)) throw new Usage(`--fail-on takes ${allowed.join(", ")}`);
  const flag = rest.find((x) => x.startsWith("--"));
  if (flag) throw new Usage(`unknown option ${flag}`);
  return command === "check" ? runCheck(rest, failOn) : runCompare(rest, failOn);
}

try {
  process.exitCode = main(process.argv.slice(2));
} catch (e) {
  if (!(e instanceof Usage)) throw e;
  console.error(e.message ? `${e.message}\n\n${USAGE}` : USAGE);
  process.exitCode = 2;
}
