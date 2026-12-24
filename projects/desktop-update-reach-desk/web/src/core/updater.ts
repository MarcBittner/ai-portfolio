import semver from "semver";
import { darwinVersion, findOnDisk } from "./feed.ts";
import type { Arch, Build, FeedFile, InstalledGroup, Outcome, OutcomeKind, Platform, WinSignature } from "./types.ts";

export const kernelVersion = (platform: Platform, os: string) => (platform === "mac" ? darwinVersion(os) : os);

/** The status Windows reports for this file on a given day, as far as the file alone can tell. */
export function signatureStatus(s: WinSignature, day: string): "Valid" | "NotSigned" | "HashMismatch" | "NotTimeValid" | "UnknownError" {
  if (s.state === "none") return "NotSigned";
  if (s.state === "altered") return "HashMismatch";
  if (s.state === "unreadable" || !s.notBefore || !s.notAfter) return "UnknownError";
  const when = s.timestamp ?? new Date(`${day}T00:00:00Z`);
  return when >= s.notBefore && when <= new Date(s.notAfter.getTime() + 86_399_999) ? "Valid" : "NotTimeValid";
}

function parseDn(name: string): Map<string, string> {
  const out = new Map<string, string>();
  if (!name.includes("=")) return out;
  for (const part of name.match(/(?:"(?:[^"]|"")*"|\\.|[^",;+\\])+/g) ?? []) {
    const at = part.indexOf("=");
    if (at > 0) out.set(part.slice(0, at).trim(), part.slice(at + 1).trim().replace(/^"|"$/g, "").replace(/\\(.)/g, "$1"));
  }
  return out;
}

/** A plain name must equal the certificate's CN; a full name must agree in each part it gives. */
export function acceptsSigner(trusts: string[], subject: Record<string, string>): boolean {
  return trusts.some((name) => {
    const dn = parseDn(name);
    return dn.size ? [...dn].every(([key, value]) => subject[key] === value) : name === subject.CN;
  });
}

const isArm = (f: FeedFile) => f.url.includes("arm64");

/** The file this copy downloads. electron-updater goes by the file name, not by what is inside. */
export function pickFile(platform: Platform, files: FeedFile[], arch: Arch): FeedFile | { log: string } {
  const pool = platform === "win" ? files
    : arch === "arm64" && files.some(isArm) ? files.filter(isArm) : files.filter((f) => !isArm(f));
  if (!pool.length) return { log: "No files provided" };
  const extension = platform === "win" ? ".exe" : ".zip";
  const packages = pool.filter((f) => f.url.toLowerCase().endsWith(extension));
  const found = packages.find((f) => f.url.includes(arch)) ?? packages[0];
  if (found) return found;
  if (platform === "win") return pool[0]!;
  return pool.find((f) => !/\.(pkg|dmg)$/i.test(f.url)) ?? { log: "ZIP file not provided" };
}

/** What one installed copy does when it next checks for an update, in the order electron-updater works. */
export function checkForUpdate(build: Build, group: InstalledGroup, day: string): Outcome {
  const { feed, feedName } = build;
  const all = group.users;
  const say = (kind: OutcomeKind, why: string, log = "", file: string | null = null, offered = all): Outcome =>
    ({ kind, offered, log, why, file });

  if (!feed) {
    return build.feedProblem === "missing"
      ? say("refuses", `There is no ${feedName} to read.`, `Cannot find channel "${feedName}" update info`)
      : say("refuses", `${feedName} is not valid: ${build.feedProblem}.`, `Cannot parse update info from ${feedName}`);
  }
  if (!semver.valid(feed.version)) {
    return say("refuses", `"${feed.version}" is not a version like 1.9.0.`,
      `This file could not be downloaded, or the latest version (from update server) does not have a valid semver version: "${feed.version}"`);
  }
  if (!semver.gt(feed.version, group.version)) return say("current", `Already on ${group.version}.`);

  const kernel = kernelVersion(group.platform, group.os);
  const minimum = feed.minimumSystemVersion;
  // The library logs a warning and carries on when the minimum is not a full x.y.z number.
  if (minimum && semver.valid(minimum) && semver.valid(kernel) && semver.lt(kernel, minimum)) {
    const [system, kind] = group.platform === "mac" ? ["Darwin ", "this Mac runs"] : ["Windows ", "this PC runs"];
    return say("held", `Kept on ${group.version} on purpose: the feed asks for ${system}${minimum}, ${kind} ${kernel}.`);
  }
  const offered = feed.stagingPercentage === null ? all : Math.round((all * feed.stagingPercentage) / 100);
  if (offered === 0) return say("held", "Outside the staged rollout for now.");

  if (!feed.files.length) return say("refuses", "The feed lists no file.", "No files provided", null, offered);
  if (feed.files.some((f) => !f.sha512)) {
    return say("refuses", "A file in the feed has no sha512.", "Update info doesn't contain nor sha256 neither sha512 checksum", null, offered);
  }
  const picked = pickFile(group.platform, feed.files, group.arch);
  if ("log" in picked) {
    const chip = group.arch === "arm64" ? "Apple silicon" : "Intel";
    return say("refuses", `The feed has no zip for ${chip} Macs.`, picked.log, null, offered);
  }
  const url = picked.url;
  const disk = findOnDisk(build.files, url);
  if (!disk) return say("refuses", `${url} is in the feed but not in the folder.`, `Cannot download "${url}", status 404: Not Found`, url, offered);
  if (disk.sha512 !== picked.sha512) {
    return say("refuses", `The download does not match the hash in ${feedName}.`,
      `sha512 checksum mismatch, expected ${picked.sha512}, got ${disk.sha512}`, url, offered);
  }

  if (disk.win) {
    if (group.trusts.length) {
      const status = signatureStatus(disk.win.signature, day);
      const { subject, subjectText } = disk.win.signature;
      const log = `New version ${feed.version} is not signed by the application owner: publisherNames: ${group.trusts.join(" | ")}, raw info: Status ${status}, Subject ${subjectText || "none"}`;
      if (status !== "Valid") return say("refuses", `Windows reports the signature as ${status}.`, log, url, offered);
      if (!acceptsSigner(group.trusts, subject)) {
        return say("locked", `This copy only accepts "${group.trusts.join('" or "')}". The file is signed by "${subject.CN}".`, log, url, offered);
      }
    }
    if (group.arch !== "arm64" && url.includes("arm64")) {
      return say("breaks", "It downloads the ARM installer, the only one offered, and that app cannot start here.", "", url, offered);
    }
    if (group.arch === "arm64" && /x64|ia32/.test(url)) {
      return say("emulated", "Gets the Intel build and runs it under emulation.", "", url, offered);
    }
    return say("updates", group.trusts.length ? "Hash and signer accepted." : "Hash accepted. This old copy checks no signer.", "", url, offered);
  }

  const mac = disk.mac!;
  if (mac.problem) return say("refuses", `The zip cannot be used: ${mac.problem}.`, "", url, offered);
  if (!mac.teamId || !group.trusts.includes(mac.teamId)) {
    const text = "Code signature did not pass validation: code failed to satisfy specified code requirement(s)";
    return mac.teamId
      ? say("locked", `This copy only accepts team ${group.trusts.join(" or ")}. The app is signed by team ${mac.teamId}.`, text, url, offered)
      : say("refuses", "The app carries no Team ID, so macOS cannot match it to the installed one.", text, url, offered);
  }
  if (group.arch !== "arm64" && !mac.archs.includes("x64")) {
    return say("breaks", "It installs an app built for Apple silicon only, which cannot start on an Intel Mac.", "", url, offered);
  }
  if (mac.minimumOs && semver.lt(kernel, darwinVersion(mac.minimumOs))) {
    return say("breaks", `It installs an app that needs macOS ${mac.minimumOs}. This Mac has ${group.os}, so the app stops opening.`, "", url, offered);
  }
  return group.arch === "arm64" && !mac.archs.includes("arm64")
    ? say("emulated", "Gets the Intel build and runs it under Rosetta.", "", url, offered)
    : say("updates", "Hash and team accepted.", "", url, offered);
}
