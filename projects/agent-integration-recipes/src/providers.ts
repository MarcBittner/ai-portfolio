/** Four invented business APIs with OAuth-style tokens: short-lived access token, rotating refresh token, rate limit. */
export type Provider = "tracker" | "chat" | "helpdesk" | "crm";
export const PROVIDERS: Record<Provider, { label: string; scopes: string }> = {
  tracker: { label: "Issue tracker", scopes: "issues:read" },
  chat: { label: "Team chat", scopes: "messages:write" },
  helpdesk: { label: "Helpdesk", scopes: "tickets:read" },
  crm: { label: "CRM", scopes: "accounts:read notes:write" },
};

export interface Faults { expired: boolean; rateLimited: boolean; revoked: boolean }

export interface Grant { access: string; refresh: string; version: number; expired: boolean; revoked: boolean; rateHits: number }

export class ApiError extends Error {
  constructor(public status: 400 | 401 | 404 | 429, message: string, public retryAfterMs = 0) { super(message); }
}

export const ISSUES = [
  { id: "ISS-412", title: "Export button does nothing on Safari", label: "bug", opened: "today" },
  { id: "ISS-409", title: "Add dark mode to the settings page", label: "feature", opened: "today" },
  { id: "ISS-407", title: "Invoice totals round the wrong way", label: "bug", opened: "yesterday" },
];
export const TICKETS = [
  { id: "T-88", account: "Juniper Labs", subject: "Sync stopped after we changed our password", priority: "high" },
];
export const ACCOUNTS = [
  { name: "Juniper Labs", plan: "Scale", renews: "2027-02-01", owner: "Sam" },
];

export class ProviderWorld {
  readonly grants = new Map<Provider, Grant>();
  readonly posted: string[] = [];
  readonly notes: string[] = [];

  constructor() { for (const p of Object.keys(PROVIDERS) as Provider[]) this.connect(p); }

  connect(p: Provider): Grant {
    const version = (this.grants.get(p)?.version ?? 0) + 1;
    const g = { access: `at_${p}_${version}`, refresh: `rt_${p}_${version}`, version, expired: false, revoked: false, rateHits: 0 };
    this.grants.set(p, g);
    return g;
  }

  apply(p: Provider, f: Faults): void {
    const g = this.grants.get(p)!;
    if (f.revoked) g.revoked = true;
    if (f.expired || f.revoked) g.expired = true;
    if (f.rateLimited) g.rateHits = 1;
  }

  refresh(p: Provider, refreshToken: string): Grant {
    const g = this.grants.get(p)!;
    if (g.revoked) throw new ApiError(400, "invalid_grant: the user removed this app's access");
    if (refreshToken !== g.refresh) throw new ApiError(400, "invalid_grant: refresh token already used");
    const rateHits = g.rateHits;
    const next = this.connect(p);
    next.rateHits = rateHits;
    return next;
  }

  request(p: Provider, accessToken: string, op: string, args: Record<string, string>): unknown {
    const g = this.grants.get(p)!;
    if (accessToken !== g.access || g.expired) throw new ApiError(401, "access token expired");
    if (g.rateHits > 0) { g.rateHits--; throw new ApiError(429, "too many requests", 250); }
    switch (`${p}.${op}`) {
      case "tracker.list": return ISSUES.filter((i) => !args.label || i.label === args.label);
      case "helpdesk.get": return found(TICKETS.find((t) => t.id === args.id), `ticket ${args.id}`);
      case "crm.get": return found(ACCOUNTS.find((a) => a.name === args.name), `account ${args.name}`);
      case "crm.note": this.notes.push(`${args.name}: ${args.note}`); return { saved: true };
      case "chat.post": this.posted.push(`#${args.channel}: ${args.text}`); return { posted: true, channel: args.channel };
      default: throw new ApiError(404, `unknown operation ${p}.${op}`);
    }
  }
}

function found<T>(v: T | undefined, what: string): T {
  if (!v) throw new ApiError(404, `no ${what}`);
  return v;
}
