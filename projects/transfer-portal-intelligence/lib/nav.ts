export type Portal = "coach" | "gm" | "agency" | "player";
export interface NavItem { href: string; label: string; group?: string }
export const PORTALS: { key: Portal; label: string; short: string; home: string }[] = [
  { key: "coach", label: "Coach and staff", short: "Coach", home: "/coach" },
  { key: "gm", label: "General manager", short: "GM", home: "/gm" },
  { key: "agency", label: "Agency", short: "Agency", home: "/agency" },
  { key: "player", label: "Player", short: "Player", home: "/player" },
];
export const NAV: Record<Portal, NavItem[]> = {
  coach: [
    { href: "/coach", label: "Today", group: "Find" }, { href: "/coach/search", label: "Search", group: "Find" }, { href: "/coach/lists", label: "Smart lists", group: "Find" }, { href: "/coach/feed", label: "Activity", group: "Find" },
    { href: "/coach/board", label: "Our board", group: "Decide" }, { href: "/coach/messages", label: "Messages", group: "Decide" }, { href: "/coach/review", label: "Destinations review", group: "Decide" },
    { href: "/coach/teams", label: "Teams", group: "Study" }, { href: "/coach/needs", label: "Who will be short", group: "Study" }, { href: "/coach/moving-up", label: "Moving up a level", group: "Study" }, { href: "/coach/trends", label: "Trends", group: "Study" },
  ],
  gm: [
    { href: "/gm", label: "Budget and roster" }, { href: "/gm/plan", label: "Plan a signing" }, { href: "/gm/pay-ranges", label: "Pay ranges" }, { href: "/gm/privacy", label: "What agents may see" },
  ],
  agency: [
    { href: "/agency", label: "My clients" }, { href: "/agency/needs", label: "Teams that will be short" }, { href: "/agency/messages", label: "Messages" }, { href: "/agency/share", label: "Client list to send" },
  ],
  player: [
    { href: "/player", label: "My page" }, { href: "/player/film", label: "Film and story" }, { href: "/player/school", label: "Classes" }, { href: "/player/privacy", label: "Who sees what" },
    { href: "/player/interest", label: "Interest" }, { href: "/player/agent", label: "My agent" }, { href: "/player/market", label: "Players like me" },
  ],
};
export function portalOf(path: string): Portal | null {
  const p = path.split("/")[1];
  return p === "gm" || p === "agency" || p === "player" ? p : p === "coach" || p === "players" || p === "data" ? "coach" : null;
}
/** Money, agents and private facts exist for invented players only, so these portals always show them. */
export const forcedSample = (path: string) => ["gm", "agency", "player"].includes(portalOf(path) ?? "") || path.startsWith("/coach/review") || path.startsWith("/coach/messages");
