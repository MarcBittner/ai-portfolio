import { BUILDS, type Build, type Capability, type Platform } from "./handoff";

export const FEATURES: { id: Capability; name: string }[] = [
  { id: "openChapter", name: "Open this chapter in the app" },
  { id: "openPage", name: "Resume on the same page" },
  { id: "keepLanguage", name: "Keep the chosen language" },
  { id: "readingEvents", name: "Count app reads the same way as web" },
];

export type Row = {
  id: Capability;
  name: string;
  coverage: Record<Platform, number>;
  ready: boolean;
  owner: "Nobody" | "Partner app team" | "Our web team";
  next: string;
};

export function coverage(platform: Platform, cap: Capability, builds: Build[] = BUILDS): number {
  return builds.filter((b) => b.platform === platform && b.can.includes(cap)).reduce((sum, b) => sum + b.share, 0);
}

const newest = (platform: Platform, builds: Build[]) => builds.filter((b) => b.platform === platform).at(-1)!;

/** A feature ships when enough readers on both platforms have a build that handles it. Blockers sort first. */
export function releasePlan(minimum: number, builds: Build[] = BUILDS): Row[] {
  const rows = FEATURES.map(({ id, name }): Row => {
    const cov = { iOS: coverage("iOS", id, builds), Android: coverage("Android", id, builds) };
    const short = (["iOS", "Android"] as const).filter((p) => cov[p] < minimum);
    const missing = short.filter((p) => !newest(p, builds).can.includes(id));
    if (!short.length) return { id, name, coverage: cov, ready: true, owner: "Nobody", next: "Ship it." };
    if (missing.length)
      return {
        id, name, coverage: cov, ready: false, owner: "Partner app team",
        next: `Ask for this in the next ${missing.join(" and ")} build; agree the link and event fields first.`,
      };
    return {
      id, name, coverage: cov, ready: false, owner: "Our web team",
      next: `Ship behind a fallback and wait for ${short.join(" and ")} readers to update.`,
    };
  });
  const rank = { "Partner app team": 0, "Our web team": 1, Nobody: 2 };
  return rows.sort((a, b) => rank[a.owner] - rank[b.owner]);
}
