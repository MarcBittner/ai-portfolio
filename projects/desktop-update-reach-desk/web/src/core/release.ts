import { inflate, readMacZip } from "./macapp.ts";
import { parseAppUpdate, parseFeed, withFeed } from "./feed.ts";
import { base64, hash, hashesBeforeSigning, readInstaller } from "./pe.ts";
import type { Build, FileFacts, Platform, Release, ReleaseFile } from "./types.ts";

const FEEDS = { win: "latest.yml", mac: "latest-mac.yml" } as const;
const UNPACKED = /(^|\/)win-[^/]*unpacked\/resources\/app-update\.yml$/;
const base = (name: string) => name.split("/").at(-1)!;

/** True for the few files of a dist folder this desk reads; the unpacked app holds thousands of others. */
export function isReleaseFile(name: string): boolean {
  if (UNPACKED.test(name)) return true;
  if (/(^|\/)(win|mac|linux)[^/]*unpacked\/|\.app\//.test(name)) return false;
  return base(name) === FEEDS.win || base(name) === FEEDS.mac || /\.(exe|zip)(\.blockmap)?$/i.test(name);
}

async function blockmapBytes(bytes: Uint8Array): Promise<number | null> {
  try {
    const map = JSON.parse(new TextDecoder().decode(await inflate(bytes, "gzip"))) as { files: { sizes: number[] }[] };
    return map.files.flatMap((f) => f.sizes).reduce((a, b) => a + b, 0);
  } catch {
    return -1;
  }
}

function sizeInFeed(feedText: string, name: string): number | null {
  try {
    return parseFeed(feedText).files.find((f) => f.url === name || f.url === name.replaceAll(" ", "-"))?.size ?? null;
  } catch {
    return null;
  }
}

async function readFile(file: ReleaseFile, all: ReleaseFile[], feedText: string): Promise<FileFacts> {
  const name = base(file.name);
  const map = all.find((f) => base(f.name) === `${name}.blockmap`);
  const sha512 = base64(await hash("SHA-512", file.bytes));
  const isWindows = /\.exe$/i.test(name);
  return {
    name, size: file.bytes.length, sha512,
    ...(isWindows ? { win: await readInstaller(file.bytes) } : { mac: await readMacZip(file.bytes) }),
    beforeSigning: isWindows && !feedText.includes(sha512) ? await hashesBeforeSigning(file.bytes, sizeInFeed(feedText, name)) : [],
    blockmapBytes: map ? await blockmapBytes(map.bytes) : null,
  };
}

async function readBuild(platform: Platform, all: ReleaseFile[]): Promise<Build | null> {
  const feedName = FEEDS[platform];
  const feedFile = all.find((f) => base(f.name) === feedName);
  const packages = all.filter((f) => (platform === "win" ? /\.exe$/i : /\.zip$/i).test(f.name));
  if (!feedFile && !packages.length) return null;
  const feedText = feedFile ? new TextDecoder().decode(feedFile.bytes) : null;
  const files: FileFacts[] = [];
  // One at a time: two 100 MB installers copied at once is what makes a browser tab give up.
  for (const file of packages) files.push(await readFile(file, all, feedText ?? ""));
  const config = platform === "win" ? all.find((f) => UNPACKED.test(f.name)) : undefined;
  const appUpdateText = config ? new TextDecoder().decode(config.bytes) : null;
  let appUpdate = null;
  try {
    appUpdate = appUpdateText === null ? null : parseAppUpdate(appUpdateText);
  } catch {
    // Reported as an unreadable app-update.yml by the judge.
  }
  const empty: Build = { platform, feedName, feedText, feed: null, feedProblem: "missing", files, appUpdateText, appUpdate };
  return feedText === null ? empty : withFeed(empty, feedText);
}

export async function readRelease(files: ReleaseFile[]): Promise<Release> {
  const wanted = files.filter((f) => isReleaseFile(f.name));
  const win = await readBuild("win", wanted);
  const mac = await readBuild("mac", wanted);
  if (!win && !mac) {
    throw new Error("No release found. The folder needs latest.yml with an .exe, or latest-mac.yml with a .zip.");
  }
  return { win, mac };
}
