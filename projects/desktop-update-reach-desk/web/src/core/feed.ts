import { dump, load } from "js-yaml";
import semver from "semver";
import type { AppUpdate, Build, Feed, FeedFile, FileFacts } from "./types.ts";

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const optional = (v: unknown) => (v === undefined || v === null ? null : String(v));

export function parseFeed(text: string): Feed {
  const raw = load(text);
  if (!isRecord(raw)) throw new Error("the feed is empty or not a list of fields");
  const listed = Array.isArray(raw.files) && raw.files.length ? raw.files : raw.path ? [{ url: raw.path, sha512: raw.sha512 }] : [];
  const files = listed.filter(isRecord).map((f): FeedFile => ({
    url: String(f.url ?? ""),
    ...(f.sha512 ? { sha512: String(f.sha512) } : {}),
    ...(typeof f.size === "number" ? { size: f.size } : {}),
  }));
  const staging = Number.parseInt(String(raw.stagingPercentage), 10);
  return {
    version: String(raw.version ?? ""), files, minimumSystemVersion: optional(raw.minimumSystemVersion),
    stagingPercentage: Number.isNaN(staging) ? null : Math.max(0, Math.min(100, staging)),
  };
}

export function withFeed(build: Build, text: string): Build {
  try {
    return { ...build, feedText: text, feed: parseFeed(text), feedProblem: null };
  } catch (error) {
    return { ...build, feedText: text, feed: null, feedProblem: (error as Error).message.split("\n")[0]! };
  }
}

export function parseAppUpdate(text: string): AppUpdate {
  const raw = load(text);
  if (!isRecord(raw)) throw new Error("app-update.yml is empty or not a list of fields");
  const names = raw.publisherName;
  return {
    url: optional(raw.url)?.replace(/\/+$/, "") ?? null,
    publishers: names === undefined || names === null ? [] : (Array.isArray(names) ? names : [names]).map(String),
  };
}

/** electron-builder writes dashes into the feed where the file on disk has spaces. */
export function findOnDisk(files: FileFacts[], url: string): FileFacts | null {
  let name = url;
  try {
    name = decodeURIComponent(url);
  } catch {
    // Not percent-encoded: the plain text is the name.
  }
  name = name.split("/").at(-1)!;
  return files.find((f) => f.name === name) ?? files.find((f) => f.name.replaceAll(" ", "-") === name) ?? null;
}

/** macOS 12 runs on Darwin 21. The numbering changed with macOS 26, which runs on Darwin 25. */
export function darwinVersion(macos: string): string {
  const [major = 0, minor = 0] = macos.split(".").map((n) => Number.parseInt(n, 10) || 0);
  if (major === 10) return `${minor + 4}.0.0`;
  return `${major >= 26 ? major - 1 : major + 9}.${minor}.0`;
}

export function highestMinimumOs(files: FileFacts[]): string | null {
  const all = files.flatMap((f) => (f.mac?.minimumOs ? [f.mac.minimumOs] : []));
  return all.sort((a, b) => semver.compare(semver.coerce(b) ?? "0.0.0", semver.coerce(a) ?? "0.0.0"))[0] ?? null;
}

/** Rewrites hash and size from the bytes on disk and adds what the folder shows is missing. */
export function correctFeed(build: Build): { text: string; changes: string[] } {
  const { feed, feedText } = build;
  if (!feed || feedText === null) return { text: feedText ?? "", changes: [] };
  const changes: string[] = [];
  const files = feed.files.map((f) => {
    const disk = findOnDisk(build.files, f.url);
    if (!disk || disk.sha512 === f.sha512) return f;
    changes.push(`${f.url}: hash and size taken from the file as it is now`);
    return { url: f.url, sha512: disk.sha512, size: disk.size };
  });
  const raw = load(feedText) as Record<string, unknown>;
  if (build.platform === "mac") {
    for (const disk of build.files.filter((f) => f.mac && f.mac.version === feed.version)) {
      if (files.some((f) => findOnDisk([disk], f.url))) continue;
      files.push({ url: disk.name.replaceAll(" ", "-"), sha512: disk.sha512, size: disk.size });
      changes.push(`${disk.name}: added, it was in the folder but not in the feed`);
    }
    const minimum = highestMinimumOs(build.files);
    const current = feed.minimumSystemVersion;
    if (minimum && (!current || !semver.valid(current) || semver.lt(current, darwinVersion(minimum)))) {
      raw.minimumSystemVersion = darwinVersion(minimum);
      changes.push(`minimumSystemVersion: ${raw.minimumSystemVersion}, the Darwin number of macOS ${minimum}`);
    }
  }
  if (!changes.length) return { text: feedText, changes };
  const { version, files: _files, path: _path, sha512: _sha512, ...rest } = raw;
  const text = dump({ version, files, path: files[0]?.url, sha512: files[0]?.sha512, ...rest }, { lineWidth: -1, sortKeys: false });
  return { text, changes };
}
