// The same rules as the screen, for a release job: exits 1 when a platform must be held.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { correctFeed, withFeed } from "./core/feed.ts";
import { parseInstalled } from "./core/installed.ts";
import { judge } from "./core/judge.ts";
import { isReleaseFile, readRelease } from "./core/release.ts";

const USAGE = "Usage: npm run check -- <dist folder> --installed <installed.csv> [--day YYYY-MM-DD] [--fix]";

async function main(): Promise<number> {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { installed: { type: "string" }, day: { type: "string" }, fix: { type: "boolean", default: false } },
  });
  const [folder] = positionals;
  const day = values.day ?? new Date().toISOString().slice(0, 10);
  if (!folder || !values.installed || !/^\d{4}-\d\d-\d\d$/.test(day)) throw new Error(USAGE);
  const { groups, problems } = parseInstalled(readFileSync(values.installed, "utf8"));
  if (problems.length) throw new Error(problems.join("\n"));
  const names = (readdirSync(folder, { recursive: true }) as string[]).map((n) => n.replaceAll("\\", "/")).filter(isReleaseFile);
  const release = await readRelease(names.map((name) => ({ name, bytes: new Uint8Array(readFileSync(join(folder, name))) })));

  let hold = false;
  for (let build of [release.win, release.mac]) {
    if (!build) continue;
    if (values.fix) {
      const { text, changes } = correctFeed(build);
      if (changes.length) {
        const name = names.find((n) => n.split("/").at(-1) === build!.feedName)!;
        writeFileSync(join(folder, name), text);
        for (const change of changes) console.log(`fixed ${build.feedName}: ${change}`);
        build = withFeed(build, text);
      }
    }
    const j = judge(build, groups, day);
    hold ||= !j.go;
    console.log(`${build.platform === "win" ? "Windows" : "macOS"} ${j.version}: ${j.go ? "GO" : "HOLD"}, reaches ${j.arrive} of ${j.total} installed copies`);
    for (const c of j.checks) console.log(`  ${c.status.padEnd(5)} ${c.line}${c.status === "ok" ? "" : `\n        ${c.detail}`}`);
    for (const { group, outcome } of j.groups) {
      console.log(`  ${String(group.users).padStart(6)} on ${group.version} ${group.arch} (${group.os}): ${outcome.kind}. ${outcome.why}`);
    }
  }
  return hold ? 1 : 0;
}

main().then((code) => { process.exitCode = code; }, (error: Error) => {
  console.error(error.message);
  process.exitCode = 2;
});
