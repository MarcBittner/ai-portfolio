import semver from "semver";
import { darwinVersion, findOnDisk, highestMinimumOs } from "./feed.ts";
import type { Build, FileFacts, InstalledGroup, Outcome, Platform } from "./types.ts";
import { acceptsSigner, checkForUpdate, signatureStatus } from "./updater.ts";

export interface Check {
  id: "feed" | "signature" | "owner" | "systems" | "after" | "download";
  title: string;
  status: "ok" | "warn" | "block";
  line: string;
  detail: string;
}

export interface GroupResult {
  group: InstalledGroup;
  outcome: Outcome;
}

export interface Judgement {
  platform: Platform;
  version: string;
  groups: GroupResult[];
  checks: Check[];
  arrive: number;
  total: number;
  /** Copies that fail or are damaged, as opposed to those the feed leaves alone. */
  stopped: number;
  go: boolean;
}

type Finding = Omit<Check, "id" | "title">;
const ok = (line: string, detail = ""): Finding => ({ status: "ok", line, detail });
const warn = (line: string, detail: string): Finding => ({ status: "warn", line, detail });
const block = (line: string, detail: string): Finding => ({ status: "block", line, detail });

/** What still stops a release once the signer question is settled by a bridge or by leaving copies behind. */
export const otherBlocks = (j: Judgement) => j.checks.filter((c) => c.status === "block" && c.id !== "owner");

export const STOPS = ["refuses", "locked", "breaks"];
const mainFiles = (build: Build) => (build.feed?.files ?? []).flatMap((f) => findOnDisk(build.files, f.url) ?? []);
const short = (hash: string) => hash.slice(0, 8);
const sum = (results: GroupResult[], kinds: string[]) =>
  results.filter((r) => kinds.includes(r.outcome.kind)).reduce((n, r) => n + r.outcome.offered, 0);

function feedCheck(build: Build): Finding {
  const { feed, feedName } = build;
  if (!feed) {
    return build.feedProblem === "missing"
      ? block(`No ${feedName} in the folder`, "Without it no installed copy learns that there is a new version.")
      : block(`${feedName} is not valid`, `The text cannot be read: ${build.feedProblem}.`);
  }
  if (!feed.files.length) return block(`${feedName} lists no file`, "The updater needs at least one entry under files.");
  for (const f of feed.files) {
    const disk = findOnDisk(build.files, f.url);
    if (!disk) {
      if (/\.dmg$|\.pkg$/i.test(f.url)) continue;
      return block(`${f.url} is not in the folder`, `${feedName} names a file that would not be uploaded.`);
    }
    if (disk.sha512 === f.sha512) continue;
    const facts = f.sha512 ? `The hash in ${feedName} starts with ${short(f.sha512)}, the file's own with ${short(disk.sha512)}` : `${feedName} gives no hash for it`;
    if (f.sha512 && disk.beforeSigning.includes(f.sha512)) {
      return block("Installer was signed after the feed was written",
        `${facts}. Take the signature off and the file has exactly the hash in ${feedName}. So the build is right, but it was signed last.`);
    }
    return block(`Hash of ${f.url} does not match`,
      `${facts}.${disk.win && disk.win.signature.state !== "none" ? " Removing the signature does not give the hash either, so this is another build, not only a signature added later." : " The file was replaced or rebuilt after the feed was written."}`);
  }
  return ok(`${feedName} matches the files`);
}

function signatureCheck(build: Build, files: FileFacts[], day: string): Finding {
  if (!files.length) return block("No file to check", "The feed and the folder have no file in common.");
  for (const f of files) {
    if (f.win) {
      const s = f.win.signature;
      const status = signatureStatus(s, day);
      if (status === "NotSigned") return block("Installer is not signed", `${f.name} has no Authenticode signature. Copies that pin a publisher refuse it.`);
      if (status === "HashMismatch") return block("Installer was changed after signing", `The content of ${f.name} no longer matches its own signature.`);
      if (status === "UnknownError") return block("Signature cannot be read", `${f.name} is cut off, or is not a Windows installer.`);
      if (status === "NotTimeValid") return block("Certificate is not valid on the release day", `${f.name} has no usable timestamp and its certificate ran until ${date(s.notAfter)}.`);
      if (!s.timestamp) return warn(`No timestamp: every update fails after ${date(s.notAfter)}`, `${f.name} is accepted only while its certificate is. Sign with a timestamp server.`);
    } else if (f.mac) {
      if (f.mac.problem) return block("App cannot be read", `${f.name}: ${f.mac.problem}.`);
      if (!f.mac.teamId) return block("App is not signed by a team", `${f.name} has no Team ID in its signature.`);
      if (!f.mac.hardened) return warn("Hardened runtime is off", `Apple does not notarise ${f.name} without it.`);
      if (!f.mac.stapled) return warn("No notarisation ticket stapled", `${f.name} may still be notarised. A first install without internet would be blocked.`);
    }
  }
  const signer = files[0]!.win ? files[0]!.win.signature.subject.CN : files[0]!.mac!.teamId;
  return ok(build.platform === "win" ? `Signed by ${signer}, with timestamp` : `Signed by team ${signer}, ticket stapled`);
}

const date = (d: Date | null) => d?.toISOString().slice(0, 10) ?? "an unknown day";

function ownerCheck(groups: GroupResult[], signature: Finding, feedOk: boolean, files: FileFacts[]): Finding {
  if (!groups.length) return warn("No installed copies listed for this platform", "Add rows to the installed list, or nobody is protected by this check.");
  if (signature.status === "block") return block("Not reached", "The signature has to be right first.");
  const locked = groups.filter((r) => r.group.trusts.length && files.some((f) => !accepts(r.group, f)));
  const users = locked.reduce((n, r) => n + r.group.users, 0);
  if (!users) return ok("Every installed copy accepts the signer");
  const names = [...new Set(locked.flatMap((r) => r.group.trusts))].join('", "');
  const signer = files[0]?.win?.signature.subject.CN ?? files[0]?.mac?.teamId;
  return block(`${users} copies refuse this signer for good`,
    `They accept only "${names}", and this is signed by "${signer}". That list is stored inside the installed app. Only a file the old certificate signs can change it.${feedOk ? "" : " This shows up once the feed is right."}`);
}

const accepts = (group: InstalledGroup, f: FileFacts) =>
  f.win ? acceptsSigner(group.trusts, f.win.signature.subject) : group.trusts.includes(f.mac?.teamId ?? "");

function systemsCheck(build: Build, groups: GroupResult[]): Finding {
  const broken = groups.filter((r) => r.outcome.kind === "breaks");
  if (broken.length) return block(`${sum(broken, ["breaks"])} copies would install an app that cannot open`, broken[0]!.outcome.why);
  const without = groups.filter((r) => /^No files provided|^ZIP file/.test(r.outcome.log) && build.feed?.files.length);
  if (without.length) {
    return block(`${sum(without, ["refuses"])} copies find no file for their chip`,
      `${without[0]!.outcome.why} This happens when two machines each write ${build.feedName} and the second one wins.`);
  }
  const minimum = highestMinimumOs(build.files);
  const declared = build.feed?.minimumSystemVersion ?? null;
  if (minimum && (!declared || !semver.valid(declared) || semver.lt(declared, darwinVersion(minimum)))) {
    return warn("Feed does not keep old systems out",
      `The app needs macOS ${minimum}. The updater compares Darwin numbers, so the feed needs minimumSystemVersion: ${darwinVersion(minimum)}.`);
  }
  const held = groups.filter((r) => r.outcome.kind === "held" && r.outcome.why.startsWith("Kept"));
  return ok(held.length ? `${sum(held, ["held"])} copies on old systems stay where they are` : "Every chip finds its file");
}

function afterCheck(build: Build, files: FileFacts[]): Finding {
  const version = build.feed?.version ?? "";
  for (const f of files) {
    const inside = f.win ? f.win.version : f.mac?.version;
    if (inside && semver.coerce(inside)?.version !== semver.coerce(version)?.version) {
      return block(`The file reports ${inside}, the feed says ${version}`, "After installing it, the app would see the same update again, without end.");
    }
  }
  if (build.platform === "mac") return ok(`Reports ${version} after the update`);
  if (!build.appUpdate) {
    return warn("app-update.yml not seen", "Include win-unpacked/resources/app-update.yml to check that this build accepts the next one.");
  }
  const { publishers } = build.appUpdate;
  if (!publishers.length) return warn("This build checks no publisher", "Its next update is accepted from any signer. Set publisherName in the build.");
  const signer = files[0]?.win?.signature.subject;
  if (signer && !acceptsSigner(publishers, signer)) {
    return block("This build would refuse its own successor",
      `Its app-update.yml accepts only "${publishers.join('", "')}", but it is signed by "${signer.CN ?? "nobody"}". The update after this one would be refused by everybody.`);
  }
  return ok(`Accepts the next build from ${publishers.join(" and ")}`);
}

function downloadCheck(files: FileFacts[]): Finding {
  for (const f of files) {
    if (f.blockmapBytes === null) return warn("No blockmap", `${f.name} has none, so each copy downloads the whole file.`);
    if (f.blockmapBytes !== f.size) {
      return warn("Blockmap is out of date",
        f.blockmapBytes < 0 ? `The one for ${f.name} cannot be read. The updater falls back to the whole file.`
          : `It covers ${f.blockmapBytes.toLocaleString("en")} of ${f.size.toLocaleString("en")} bytes. The updater falls back to the whole file.`);
    }
  }
  return ok("Blockmap fits, copies download only what changed");
}

export function judge(build: Build, installed: InstalledGroup[], day: string): Judgement {
  const groups = installed.filter((g) => g.platform === build.platform)
    .map((group) => ({ group, outcome: checkForUpdate(build, group, day) }));
  const files = mainFiles(build);
  const feed = feedCheck(build);
  const signature = signatureCheck(build, files, day);
  const mac = build.platform === "mac";
  const checks: Check[] = [
    { id: "feed", title: "Feed matches the files", ...feed },
    { id: "signature", title: mac ? "Signed, with a notarisation ticket" : "Signed and timestamped", ...signature },
    { id: "owner", title: "Installed copies accept the signer", ...ownerCheck(groups, signature, feed.status !== "block", files) },
    { id: "systems", title: "Every chip and system is served", ...systemsCheck(build, groups) },
    { id: "after", title: "It accepts the update after it", ...afterCheck(build, files) },
    { id: "download", title: "Small download", ...downloadCheck(files) },
  ];
  const stopped = sum(groups, STOPS);
  return {
    platform: build.platform, version: build.feed?.version ?? "?", groups, checks,
    arrive: sum(groups, ["updates", "emulated"]), total: groups.reduce((n, r) => n + r.group.users, 0), stopped,
    go: stopped === 0 && checks.every((c) => c.status !== "block"),
  };
}
