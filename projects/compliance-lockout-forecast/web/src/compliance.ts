import { applied, conflicts, effective, type Conflict } from "./assign";
import { DAY, ENCRYPT, WARNING, dayAfter, platformOf, type CompliancePolicy, type ManagedDevice, type Tenant } from "./graph";

/** A PC that synced this recently is expected to pick up a changed profile. */
export const ACTIVE_DAYS = 3;
/** Days from a corrected profile to a disk that is encrypted and reported as such. */
export const ENCRYPT_DAYS = 2;

export type Cause =
  | "profile-conflict" | "encryption-pending" | "encryption-not-set" | "not-syncing" | "os-version" | "jailbroken"
  | "not-seen" | "no-policy" | "unmanaged-phone" | "unmanaged-pc" | "no-device-identity" | "not-joined" | "blocked" | "other";

export interface Failure { cause: Cause; policy?: CompliancePolicy; check: string; found: string; conflict?: Conflict }
export interface DeviceState { compliant: boolean; inGrace: boolean; graceEnds?: number; failures: Failure[] }

const TYPE_PLATFORM: Record<string, string> = { windows10: "windows", macOS: "macOS", ios: "iOS", android: "android" };
const JUDGED = new Set(["bitLockerEnabled", "storageRequireEncryption", "osMinimumVersion", "securityBlockJailbrokenDevices"]);

export function policyPlatform(p: CompliancePolicy): string {
  const type = p["@odata.type"].replace("#microsoft.graph.", "");
  return Object.entries(TYPE_PLATFORM).find(([k]) => type.startsWith(k))?.[1] ?? "unknown";
}

/** Checks a policy switches on that this forecast cannot see in a device record. */
export function unjudged(p: CompliancePolicy): string[] {
  return Object.entries(p)
    .filter(([k, v]) => !JUDGED.has(k) && (v === true || /M(in|ax)imumVersion$/.test(k) && typeof v === "string" && v))
    .map(([k]) => k);
}

export function compareVersions(a: string, b: string): number {
  const [x, y] = [a, b].map((v) => v.split(".").map((n) => parseInt(n, 10) || 0));
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] ?? 0) - (y[i] ?? 0);
    if (d) return d;
  }
  return 0;
}

export const isActive = (t: Tenant, d: ManagedDevice) => Date.parse(t.asOf) - Date.parse(d.lastSyncDateTime) <= ACTIVE_DAYS * DAY;

export function graceHours(p: CompliancePolicy): number {
  const hours = p.scheduledActionsForRule.flatMap((r) => r.scheduledActionConfigurations).filter((a) => a.actionType === "block").map((a) => a.gracePeriodHours);
  return hours.length ? Math.min(...hours) : 0;
}

function encryption(t: Tenant, d: ManagedDevice, day: number): Omit<Failure, "policy" | "check"> | null {
  if (d.isEncrypted) return null;
  const conflict = conflicts(t, d).find((c) => c.setting === ENCRYPT || c.setting === WARNING);
  if (conflict) return { cause: "profile-conflict", found: "not encrypted, two profiles disagree", conflict };
  if (effective(t, d, ENCRYPT) === `${ENCRYPT}_1` && effective(t, d, WARNING) === `${WARNING}_0`) {
    if (!isActive(t, d)) return { cause: "not-syncing", found: `not encrypted, last sync ${d.lastSyncDateTime.slice(0, 10)}` };
    return day >= ENCRYPT_DAYS ? null : { cause: "encryption-pending", found: "encryption has started but is not reported yet" };
  }
  return { cause: "encryption-not-set", found: "not encrypted, no profile turns silent encryption on" };
}

/** Whether Entra would see this device as compliant at the end of that day (UTC), so a lockout at noon counts for its own day. */
export function deviceState(t: Tenant, d: ManagedDevice, day: number): DeviceState {
  const now = (Math.floor(dayAfter(t.asOf, day) / DAY) + 1) * DAY - 1;
  const silent = (now - Date.parse(d.lastSyncDateTime)) / DAY;
  if (!isActive(t, d) && silent > t.settings.deviceComplianceCheckinThresholdDays) {
    return { compliant: false, inGrace: false, failures: [{ cause: "not-seen", check: `checked in within ${t.settings.deviceComplianceCheckinThresholdDays} days`, found: `last sync ${d.lastSyncDateTime.slice(0, 10)}` }] };
  }
  const platform = platformOf(d.operatingSystem);
  const policies = t.deviceCompliancePolicies.filter((p) => policyPlatform(p) === platform && applied(t, p.assignments, d).applies);
  if (policies.length === 0) {
    return t.settings.secureByDefault
      ? { compliant: false, inGrace: false, failures: [{ cause: "no-policy", check: "a compliance policy is assigned", found: "none" }] }
      : { compliant: true, inGrace: false, failures: [] };
  }
  const failures: Failure[] = [];
  let compliant = true;
  let graceEnds: number | undefined;
  for (const policy of policies) {
    const own: Failure[] = [];
    if (policy.bitLockerEnabled === true || policy.storageRequireEncryption === true) {
      const e = encryption(t, d, day);
      if (e) own.push({ ...e, policy, check: "disk encrypted" });
    }
    const min = policy.osMinimumVersion;
    if (typeof min === "string" && min && compareVersions(d.osVersion, min) < 0) {
      own.push({ cause: "os-version", policy, check: `version ${min} or later`, found: d.osVersion });
    }
    if (policy.securityBlockJailbrokenDevices === true && d.jailBroken?.toLowerCase() === "true") {
      own.push({ cause: "jailbroken", policy, check: "not jailbroken", found: "jailbroken" });
    }
    if (!own.length) continue;
    failures.push(...own);
    const since = Math.max(Date.parse(policy.createdDateTime), Date.parse(d.enrolledDateTime));
    const ends = since + graceHours(policy) * 3_600_000;
    if (now < ends) graceEnds = Math.min(graceEnds ?? Infinity, ends);
    else compliant = false;
  }
  return { compliant, inGrace: compliant && failures.length > 0, graceEnds, failures };
}
