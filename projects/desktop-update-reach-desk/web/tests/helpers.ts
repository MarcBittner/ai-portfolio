import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { parseInstalled } from "../src/core/installed.ts";
import { readRelease } from "../src/core/release.ts";
import { SAMPLE_INSTALLED } from "../src/core/samples.ts";
import type { InstalledGroup, ReleaseFile } from "../src/core/types.ts";

export const samples = fileURLToPath(new URL("../public/samples/", import.meta.url));
const index = JSON.parse(readFileSync(`${samples}index.json`, "utf8")) as Record<string, string[]>;

export const sampleFiles = (id: string): ReleaseFile[] =>
  index[id]!.map((name) => ({ name, bytes: new Uint8Array(readFileSync(`${samples}${id}/${name}`)) }));

export const sample = (id: string) => readRelease(sampleFiles(id));

export const installed = parseInstalled(SAMPLE_INSTALLED).groups;
export const DAY = "2026-03-16";

export const group = (over: Partial<InstalledGroup> = {}): InstalledGroup => ({
  platform: "win", arch: "x64", version: "1.8.4", os: "10.0.26100", trusts: ["Cuebird Software Ltd"],
  users: 100, weeklyOpen: 0.5, ...over,
});
