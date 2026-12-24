import { deviceState, unjudged, type Cause, type DeviceState, type Failure } from "./compliance";
import { platformOf, type ConditionalAccessPolicy, type ManagedDevice, type SignIn, type Tenant, type User } from "./graph";
import { deviceByEntraId, distinctSignIns, groupById, hasProtectedApps, memberSet, owns } from "./index";

const OFFICE365 = new Set([
  "00000002-0000-0ff1-ce00-000000000000", // Exchange Online
  "00000003-0000-0ff1-ce00-000000000000", // SharePoint Online
  "cc15fd57-2c6c-4117-a88c-83b1d56b4bbe", // Teams
]);
const NOBODY: string[] = [];
const CLIENT: Record<string, string> = {
  Browser: "browser",
  "Mobile Apps and Desktop clients": "mobileAppsAndDesktopClients",
  "Exchange ActiveSync": "exchangeActiveSync",
};
const READ_CONDITIONS = new Set(["users", "applications", "platforms", "clientAppTypes"]);
const READ_USERS = new Set(["includeUsers", "excludeUsers", "includeGroups", "excludeGroups"]);
const READ_APPS = new Set(["includeApplications", "excludeApplications"]);
const READ_CONTROLS = new Set(["block", "mfa", "passwordChange", "compliantDevice", "domainJoinedDevice", "approvedApplication", "compliantApplication"]);

/** One way a person got in during the exported days: a device or platform, and a kind of client. */
export interface Path {
  signIn: SignIn;
  apps: string[];
  platform: string;
  device?: ManagedDevice;
  state?: DeviceState;
  blocked: boolean;
  cause?: Cause;
  failures: Failure[];
}
export interface Person { user: User; paths: Path[]; cause: Cause }
export interface Forecast { locked: Person[]; partial: Person[]; covered: number; graceDevices: number; notJudged: string[] }

function inScope(t: Tenant, p: ConditionalAccessPolicy, s: SignIn): boolean {
  const u = p.conditions.users;
  const member = (ids?: string[]) => (ids ?? []).some((id) => memberSet(groupById(t.groups).get(id)?.members ?? NOBODY).has(s.userId));
  if (u.excludeUsers?.includes(s.userId) || member(u.excludeGroups)) return false;
  if (!(u.includeUsers?.includes("All") || u.includeUsers?.includes(s.userId) || member(u.includeGroups))) return false;
  const app = (ids?: string[]) => (ids ?? []).some((id) => id === "All" || id === s.resourceId || (id === "Office365" && OFFICE365.has(s.resourceId)));
  if (app(p.conditions.applications.excludeApplications) || !app(p.conditions.applications.includeApplications)) return false;
  const platform = platformOf(s.deviceDetail.operatingSystem);
  const on = (list?: string[]) => (list ?? []).some((x) => x === "all" || x === platform);
  if (p.conditions.platforms && (on(p.conditions.platforms.excludePlatforms) || !on(p.conditions.platforms.includePlatforms))) return false;
  const types = p.conditions.clientAppTypes ?? ["all"];
  return types.length === 0 || types.includes("all") || types.includes(CLIENT[s.clientAppUsed] ?? "other");
}

function judge(t: Tenant, p: ConditionalAccessPolicy, s: SignIn, state: (d: ManagedDevice) => DeviceState): Omit<Path, "apps"> {
  const platform = platformOf(s.deviceDetail.operatingSystem);
  const device = s.deviceDetail.deviceId ? deviceByEntraId(t.managedDevices).get(s.deviceDetail.deviceId) : undefined;
  const st = device && state(device);
  const base = { signIn: s, platform, device, state: st, failures: st?.failures ?? [] };
  const grant = p.grantControls;
  const controls = grant?.builtInControls ?? [];
  if (controls.includes("block")) return { ...base, blocked: true, cause: "blocked" };
  const met = controls.map((c) => {
    if (c === "compliantDevice") return st?.compliant ?? false;
    if (c === "domainJoinedDevice") return s.deviceDetail.trustType === "Hybrid Azure AD joined";
    if (c === "compliantApplication" || c === "approvedApplication") return hasProtectedApps(t, s.userId, platform);
    return true; // mfa, passwordChange and controls listed as not judged: the person is taken to be able to finish them
  });
  if (!controls.length || (grant!.operator === "AND" ? met.every(Boolean) : met.some(Boolean))) return { ...base, blocked: false };
  let cause: Cause = "other";
  if (controls.includes("compliantDevice") && !st?.compliant) {
    const phone = platform === "iOS" || platform === "android";
    if (st) cause = st.failures[0]?.cause ?? "other";
    else if (phone) cause = "unmanaged-phone";
    else cause = !s.deviceDetail.deviceId && owns(t, s.userId, platform) ? "no-device-identity" : "unmanaged-pc";
  } else if (controls.includes("domainJoinedDevice")) cause = "not-joined";
  return { ...base, blocked: true, cause };
}

export function personPaths(t: Tenant, policyId: string, day: number): Map<string, Path[]> {
  const policy = t.conditionalAccessPolicies.find((p) => p.id === policyId);
  const out = new Map<string, Map<string, Path>>();
  if (!policy) return new Map();
  const states = new Map<string, DeviceState>();
  const state = (d: ManagedDevice) => {
    if (!states.has(d.id)) states.set(d.id, deviceState(t, d, day));
    return states.get(d.id)!;
  };
  for (const s of distinctSignIns(t.signIns)) {
    if (!inScope(t, policy, s)) continue;
    const paths = out.get(s.userId) ?? new Map<string, Path>();
    out.set(s.userId, paths);
    const key = [s.deviceDetail.deviceId || platformOf(s.deviceDetail.operatingSystem), s.clientAppUsed, s.deviceDetail.deviceId ? "" : s.deviceDetail.browser].join("|");
    const known = paths.get(key);
    if (!known) paths.set(key, { ...judge(t, policy, s, state), apps: [s.resourceDisplayName] });
    else if (!known.apps.includes(s.resourceDisplayName)) known.apps.push(s.resourceDisplayName);
  }
  return new Map([...out].map(([user, paths]) => [user, [...paths.values()]]));
}

/** Runs the exported sign-ins again, as if the policy were on and the devices were in the state expected that day. */
export function forecast(t: Tenant, policyId: string, day: number): Forecast {
  const people = personPaths(t, policyId, day);
  const users = new Map(t.users.map((u) => [u.id, u]));
  const out: Forecast = { locked: [], partial: [], covered: people.size, graceDevices: 0, notJudged: notJudged(t, policyId) };
  const grace = new Set<string>();
  for (const [id, paths] of people) {
    for (const p of paths) if (p.state?.inGrace) grace.add(p.device!.id);
    const blocked = paths.filter((p) => p.blocked);
    if (!blocked.length) continue;
    const user = users.get(id) ?? { id, userPrincipalName: id, displayName: id };
    (blocked.length === paths.length ? out.locked : out.partial).push({ user, paths, cause: blocked[0].cause! });
  }
  out.graceDevices = grace.size;
  return out;
}

function notJudged(t: Tenant, policyId: string): string[] {
  const p = t.conditionalAccessPolicies.find((x) => x.id === policyId);
  const used = (v: unknown) => v != null && v !== false && !(Array.isArray(v) && v.length === 0);
  const out: string[] = [];
  if (p) {
    const unread = (from: object, read: Set<string>) => Object.entries(from).filter(([k, v]) => !read.has(k) && !k.includes("@odata") && used(v)).map(([k]) => k);
    const users = unread(p.conditions.users, READ_USERS);
    const targets = users.filter((k) => k.startsWith("include"));
    if (targets.length) out.push(`"${p.displayName}" uses ${targets.join(", ")}. The forecast does not read that. People it targets only that way are missing from the counts.`);
    const names = [...unread(p.conditions, READ_CONDITIONS), ...unread(p.conditions.applications, READ_APPS), ...users.filter((k) => !targets.includes(k))];
    if (names.length) out.push(`"${p.displayName}" uses ${names.join(", ")}. The forecast does not read that and acts as if it were not set.`);
    const controls = [...(p.grantControls?.builtInControls ?? []).filter((c) => !READ_CONTROLS.has(c)), ...["authenticationStrength", "termsOfUse", "customAuthenticationFactors"].filter((k) => used(p.grantControls?.[k]))];
    if (controls.length) out.push(`"${p.displayName}" asks for ${controls.join(", ")}. The forecast takes that as met.`);
  }
  for (const c of t.deviceCompliancePolicies) {
    const list = unjudged(c);
    if (list.length) out.push(`"${c.displayName}" also checks ${list.join(", ")}. A device export does not show that, so it is taken as met.`);
  }
  return out;
}
