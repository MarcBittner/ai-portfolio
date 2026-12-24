import semver from "semver";
import { parseAppUpdate } from "./feed.ts";
import { STOPS } from "./judge.ts";
import type { AppUpdate, Build, InstalledGroup, Outcome } from "./types.ts";
import { checkForUpdate } from "./updater.ts";

export interface MoveInputs {
  day: string;
  /** Last day the old certificate can still sign. */
  oldCertUntil: string;
  /** Whether builds can be published at a second feed address. */
  secondAddress: boolean;
  /** How many copies the team accepts to lose. */
  maxLeft: number;
}

export interface Route {
  id: "now" | "wait" | "address";
  title: string;
  possible: boolean;
  left: number;
  days: number;
  why: string;
}

export interface MovePlan {
  locked: number;
  bridgeVersion: string;
  releaseVersion: string;
  routes: Route[];
  pick: Route["id"];
  because: string;
}

const LONGEST_WAIT = 180;

/** Copies not opened once in this many days, if each week is an independent chance to open the app. */
export function notOpened(groups: InstalledGroup[], days: number): number {
  return groups.reduce((n, g) => n + g.users * (1 - g.weeklyOpen) ** (days / 7), 0);
}

export function planMove(locked: InstalledGroup[], release: string, inputs: MoveInputs): MovePlan {
  const users = locked.reduce((n, g) => n + g.users, 0);
  const highest = locked.map((g) => g.version).sort(semver.rcompare)[0] ?? release;
  const bridgeVersion = semver.inc(highest, "patch") ?? release;
  const releaseVersion = semver.gt(release, bridgeVersion) ? release : semver.inc(bridgeVersion, "patch")!;
  const canSign = inputs.day <= inputs.oldCertUntil;

  let days = 0;
  while (days < LONGEST_WAIT && notOpened(locked, days) > inputs.maxLeft) days++;
  const afterWait = notOpened(locked, days);
  const waitWorks = afterWait <= inputs.maxLeft;
  const noCert = `The old certificate stopped signing on ${inputs.oldCertUntil}, and only it can reach these copies.`;

  const routes: Route[] = [
    { id: "now", title: "Ship now, no bridge", possible: true, left: users, days: 0,
      why: "These copies keep running the old version and log an error at each check. Their users have to download the new installer by hand." },
    { id: "wait", title: "Bridge, wait, then ship on the same address", possible: canSign && waitWorks, left: Math.round(afterWait), days,
      why: !canSign ? noCert
        : !waitWorks ? `Even after ${LONGEST_WAIT} days ${Math.round(afterWait)} copies would not have been opened.`
          : `One feed can offer one version, so ${releaseVersion} is held back from every Windows copy for ${days} days. Copies not opened in that time are lost.` },
    { id: "address", title: "Bridge, and move new builds to a second address", possible: canSign && inputs.secondAddress, left: 0, days: 0,
      why: !canSign ? noCert
        : !inputs.secondAddress ? "Needs a second feed address."
          : "The old address keeps offering the bridge for good. A copy opened next year still finds it, then follows the new address. The bridge files must stay online." },
  ];
  const [now, wait, address] = routes as [Route, Route, Route];
  const [pick, because] = users <= inputs.maxLeft
    ? [now, `Losing ${users} is within the limit of ${inputs.maxLeft}, so a bridge is not worth a release.`]
    : address.possible ? [address, "Nobody is lost and nobody waits. The price is one frozen feed."]
      : wait.possible ? [wait, `With one address, ${days} days is the shortest wait that leaves at most ${inputs.maxLeft} behind.`]
        : [now, canSign ? "No wait gets the loss under your limit. Write to these users before you ship." : `${noCert} Write to these ${users} users before you ship.`];
  return { locked: users, bridgeVersion, releaseVersion, routes, pick: pick.id, because };
}

export function withAppUpdate(build: Build, text: string): Build {
  let appUpdate: AppUpdate | null = null;
  try {
    appUpdate = parseAppUpdate(text);
  } catch {
    // Left empty: rehearse() reports it.
  }
  return { ...build, appUpdateText: text, appUpdate };
}

export interface Rehearsal {
  groups: { group: InstalledGroup; first: Outcome; second: Outcome | null; arrive: number }[];
  arrive: number;
  total: number;
  go: boolean;
  sameAddress: boolean;
  problem: string | null;
}

const tidy = (address: string) => address.trim().replace(/\/+$/, "");

/** Walks each installed copy over the bridge and then on to the release, on the files of both. */
export function rehearse(
  bridge: Build, release: Build, installed: InstalledGroup[], day: string, oldAddress: string, waitDays: number,
): Rehearsal {
  const config = bridge.appUpdate;
  const target = release.appUpdate?.url ?? null;
  const version = release.feed?.version ?? "the release";
  const sameAddress = config?.url != null && config.url === tidy(oldAddress);
  let problem: string | null = null;
  if (!config) problem = "The bridge folder has no readable win-unpacked/resources/app-update.yml, so nobody can say what a bridged copy accepts.";
  else if (!target) problem = "The release has no readable app-update.yml, so its address is unknown.";
  else if (config.url !== target) {
    problem = `The bridge sends copies to ${config.url}, but ${version} is built for ${target}. Rebuild it so that both name the same address.`;
  }
  const groups = installed.filter((g) => g.platform === "win").map((group) => {
    const first = checkForUpdate(bridge, group, day);
    const moved = first.kind === "updates" || first.kind === "emulated";
    if (!moved || problem || !config) return { group, first, second: null, arrive: 0 };
    const second = checkForUpdate(release, { ...group, version: bridge.feed!.version, trusts: config.publishers }, day);
    const through = second.kind === "updates" || second.kind === "emulated" ? Math.min(first.offered, second.offered) : 0;
    const needsBridge = checkForUpdate(release, group, day).kind === "locked";
    const asleep = sameAddress && needsBridge ? Math.round(notOpened([group], waitDays)) : 0;
    return { group, first, second, arrive: Math.max(0, through - asleep) };
  });
  const bad = groups.find((g) => STOPS.includes(g.first.kind) || g.first.kind === "current" || (g.second && STOPS.includes(g.second.kind)));
  if (!problem && bad?.first.kind === "current") {
    problem = `Copies on ${bad.group.version} are not older than the bridge, so they would never take it.`;
  }
  return {
    groups, arrive: groups.reduce((n, g) => n + g.arrive, 0), total: groups.reduce((n, g) => n + g.group.users, 0),
    go: !problem && !bad, sameAddress, problem,
  };
}
