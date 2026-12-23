export type CaseSummary = {
  id: number; category: string; categoryLabel: string; handle: string; memberId: number; score: number;
  waitingMinutes: number; status: "open" | "closed"; outcome: string | null; automaticHold: string | null;
};
export type Member = {
  id: number; handle: string; age: "child" | "teen" | "adult"; ageChecked: boolean; accountDays: number; games: number; tier: string;
  permissions: { feature: string; label: string; allowed: boolean; why: string }[];
  deletion: { requested: boolean; plan: { store: string; step: "delete" | "anonymise" | "hold" | "keep"; why: string }[] };
};
export type CaseDetail = CaseSummary & {
  messages: string[];
  reasons: { text: string; weight: number }[];
  enforcements: { id: number; action: string; source: string; active: number; confirmed: number }[];
  history: { at: string; actor: string; event: string; detail: string }[];
  member: Member;
};
export type Overview = { cases: CaseSummary[]; stats: { open: number; childSafety: number; awaiting: number; reversed: number; enforced: number } };
export type Replay = { restricted: number; wronglyRestricted: number; harmCaught: number; harmMissed: number; examples: { text: string; score: number; harmful: boolean }[] };
export type Audit = { intact: boolean; events: { at: string; actor: string; event: string; subject: string; detail: string; hash: string }[] };

export const ACTIONS: Record<string, string> = {
  dismiss: "No violation",
  warn: "Warn",
  mute_24h: "Mute chat for 24 hours",
  restrict_messaging: "Turn off messaging",
  close_account: "Close account",
};

export const AGE: Record<Member["age"], string> = { child: "Under 13", teen: "13 to 17", adult: "18 or over" };

export function waiting(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export const percent = (score: number): string => `${Math.round(score * 100)}%`;
