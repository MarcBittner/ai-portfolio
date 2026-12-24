import semver from "semver";
import type { Arch, InstalledGroup, Platform } from "./types.ts";

export const COLUMNS = ["platform", "arch", "version", "os", "trusts", "users", "weekly_open_pct"] as const;
const PLATFORMS: Record<string, Platform> = { win: "win", windows: "win", win32: "win", mac: "mac", macos: "mac", darwin: "mac" };
const ARCHS: Record<string, Arch> = { x64: "x64", intel: "x64", arm64: "arm64", ia32: "ia32" };

function cells(line: string): string[] {
  const out: string[] = [];
  for (const m of line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)) {
    out.push((m[1] !== undefined ? m[1].replaceAll('""', '"') : (m[2] ?? "")).trim());
  }
  return out;
}

export const splitNames = (text: string) => text.split("|").map((n) => n.trim()).filter(Boolean);

export function parseInstalled(csv: string): { groups: InstalledGroup[]; problems: string[] } {
  const groups: InstalledGroup[] = [];
  const problems: string[] = [];
  const lines = csv.replace(/^\uFEFF/, "").split(/\r?\n/);
  const header = cells(lines[0] ?? "").map((h) => h.toLowerCase());
  const missing = COLUMNS.filter((c) => !header.includes(c));
  if (missing.length) return { groups, problems: [`Line 1 must name the columns. Missing: ${missing.join(", ")}.`] };
  lines.slice(1).forEach((line, i) => {
    if (!line.trim()) return;
    const row = cells(line);
    const get = (name: (typeof COLUMNS)[number]) => row[header.indexOf(name)] ?? "";
    const platform = PLATFORMS[get("platform").toLowerCase()];
    const arch = ARCHS[get("arch").toLowerCase()];
    const users = get("users") === "" ? Number.NaN : Number(get("users"));
    const open = get("weekly_open_pct") === "" ? Number.NaN : Number(get("weekly_open_pct"));
    const trusts = splitNames(get("trusts"));
    const bad: string[] = [];
    if (!platform) bad.push("platform (win or mac)");
    if (!arch) bad.push("arch (x64, arm64 or ia32)");
    if (!semver.valid(get("version"))) bad.push("version (like 1.8.4)");
    if (!/^\d+(\.\d+)+$/.test(get("os"))) bad.push("os (like 10.0.26100 or 15.3)");
    if (platform === "mac" && !trusts.length) bad.push("trusts (macOS rows need the Team ID)");
    if (!Number.isInteger(users) || users < 0) bad.push("users (a whole number)");
    if (!(open >= 0 && open <= 100)) bad.push("weekly_open_pct (0 to 100)");
    if (bad.length || !platform || !arch) problems.push(`Line ${i + 2}: check ${bad.join(", ")}.`);
    else groups.push({ platform, arch, version: get("version"), os: get("os"), trusts, users, weeklyOpen: open / 100 });
  });
  if (!groups.length && !problems.length) problems.push("There are no rows below the header.");
  return { groups, problems };
}

export function formatInstalled(groups: InstalledGroup[]): string {
  const quote = (s: string) => (/[",]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
  return [COLUMNS.join(","), ...groups.map((g) =>
    [g.platform, g.arch, g.version, g.os, quote(g.trusts.join(" | ")), g.users, Math.round(g.weeklyOpen * 10000) / 100].join(","))].join("\n") + "\n";
}
