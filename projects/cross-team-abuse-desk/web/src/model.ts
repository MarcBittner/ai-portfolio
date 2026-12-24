export type Account = { name: string; genuine: boolean; device: string; card: string | null; network: string; flags: Record<string, string> };
export type Option = { key: string; label: string; restricted: string[]; stopped: number; attackers: number; genuineHit: number };
export type Campaign = {
  id: string; title: string; summary: string; owner: string; dueDays: number;
  control: { label: string; unit: string; max: number; start: number };
  accounts: Account[]; options: Option[]; chosen: string | null; closedLimit: number | null;
  risk: { level: "High" | "Medium" | "Low"; sentence: string; next: string };
};
export type Decision = { campaign: string; kind: string; value: string; reason: string; at: string };
export type State = { teams: Record<string, string>; campaigns: Campaign[]; decisions: Decision[] };
export type Replay = { limit: number; attack: number; attackBlocked: number; genuine: number; genuineBlocked: number; percent: number; passes: boolean };

export const teamsInvolved = (c: Campaign) => new Set(c.accounts.flatMap((a) => Object.keys(a.flags))).size;

export function report(state: State): string {
  const lines = state.campaigns.map((c) => `${c.risk.level.toUpperCase()}: ${c.title}. ${c.risk.sentence} Next: ${c.risk.next}`);
  return ["Privacy and security risk register, quarterly", ...lines].join("\n\n");
}
