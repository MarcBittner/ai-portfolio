export interface Principal {
  actor: string;
  role: "analyst" | "member";
  memberId?: string;
}

export const DEMO_TOKENS: Record<string, Principal> = {
  "demo-analyst": { actor: "analyst", role: "analyst" },
  "demo-alice": { actor: "alice", role: "member", memberId: "alice-ceo" },
  "demo-bob": { actor: "bob", role: "member", memberId: "bob-cfo" },
};

export function authenticate(header: string | undefined): Principal | null {
  const m = /^Bearer (\S+)$/.exec(header ?? "");
  return (m && DEMO_TOKENS[m[1]!]) || null;
}

export function canIngest(p: Principal, memberId: string): boolean {
  return p.role === "analyst" || p.memberId === memberId;
}
