import { applied, conflicts, type Conflict } from "./assign";
import { graceHours, type Cause } from "./compliance";
import { forecast, type Forecast } from "./forecast";
import { ENCRYPT, T_EXCLUDE, WARNING, dayAfter, type ConditionalAccessPolicy, type ConfigurationPolicy, type Group, type ManagedDevice, type Tenant } from "./graph";

export type FixKind = "conflict" | "conflict-setting" | "app-protection" | "emergency" | "grace" | "exclude";
export interface Fix {
  id: string;
  kind: FixKind;
  title: string;
  why: string;
  cost: string;
  causes: Cause[];
  lockedAfter: number;
}
type Edit = (t: Tenant) => void;
interface Draft extends Omit<Fix, "lockedAfter"> { edit: Edit }

const NEEDED: Record<string, string> = { [ENCRYPT]: `${ENCRYPT}_1`, [WARNING]: `${WARNING}_0` };
export const GRACE_DAYS = [7, 14, 30];
const EMERGENCY = /break.?glass|emergency/i;
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function settingName(id: string): string {
  if (id === WARNING) return "Allow warning for other disk encryption";
  if (id === ENCRYPT) return "Require device encryption";
  return id;
}

export const date = (ms: number) => new Date(ms).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

function conflictDrafts(t: Tenant): Draft[] {
  const found = new Map<string, { policy: ConfigurationPolicy; conflict: Conflict; devices: ManagedDevice[]; ignored: Set<string>; via: Set<string> }>();
  for (const d of t.managedDevices) {
    if (d.isEncrypted) continue;
    for (const c of conflicts(t, d)) {
      if (!(c.setting in NEEDED)) continue;
      for (const v of c.values) {
        if (v.value === NEEDED[c.setting]) continue;
        const key = `${v.policy.id}|${c.setting}`;
        const entry = found.get(key) ?? { policy: v.policy, conflict: c, devices: [], ignored: new Set(), via: new Set() };
        entry.devices.push(d);
        v.ignored.forEach((g) => entry.ignored.add(g));
        applied(t, v.policy.assignments, d).via.forEach((k) => entry.via.add(k));
        found.set(key, entry);
      }
    }
  }
  const drafts: Draft[] = [];
  for (const { policy, conflict, devices, ignored, via } of found.values()) {
    const winner = conflict.values.find((v) => v.value === NEEDED[conflict.setting]);
    const against = winner ? `"${policy.name}" and "${winner.policy.name}" set "${settingName(conflict.setting)}" to different values, so encryption never starts.` : `"${policy.name}" keeps encryption from starting silently.`;
    const reach = t.managedDevices.filter((d) => d.operatingSystem.startsWith("Windows") && applied(t, policy.assignments, d).applies).length;
    const settingEdit: Edit = (x) => {
      const p = x.configurationPolicies.find((q) => q.id === policy.id)!;
      p.settings = p.settings.filter((s) => s.settingInstance.settingDefinitionId !== conflict.setting);
    };
    const setting = {
      title: `Take "${settingName(conflict.setting)}" out of "${policy.name}"`,
      why: against,
      cost: `Changes the profile for all ${plural(reach, "PC")} it reaches.`,
      causes: ["profile-conflict", "encryption-pending"] as Cause[],
      edit: settingEdit,
    };
    const group = via.size === 1 ? covering(t, devices, [...via][0]) : undefined;
    if (group) {
      const names = [...ignored].map((id) => t.groups.find((g) => g.id === id)?.displayName ?? id);
      const others = policy.settings.length - 1;
      drafts.push({
        id: `conflict:${policy.id}:${group.id}`,
        kind: "conflict",
        title: `Exclude "${group.displayName}" from "${policy.name}"`,
        why: against + (names.length ? ` The exclusion of "${names.join('", "')}" does not help: it is a ${[...via][0] === "device" ? "user" : "device"} group on a ${[...via][0]} assignment, which Intune does not support.` : ""),
        cost: others > 0 ? `These ${plural(group.members.length, "PC")} also lose the other ${plural(others, "setting")} of that profile.` : "The profile sets nothing else.",
        causes: ["profile-conflict", "encryption-pending"],
        edit: (x) => {
          const p = x.configurationPolicies.find((q) => q.id === policy.id)!;
          p.assignments = p.assignments.filter((a) => !(a.target["@odata.type"] === T_EXCLUDE && ignored.has(a.target.groupId!)));
          p.assignments.push({ target: { "@odata.type": T_EXCLUDE, groupId: group.id } });
        },
      });
    }
    drafts.push({ id: `setting:${policy.id}:${conflict.setting}`, kind: group ? "conflict-setting" : "conflict", ...setting });
  }
  return drafts;
}

/** The smallest group of the right kind that holds every one of these devices, or their users. */
function covering(t: Tenant, devices: ManagedDevice[], kind: string): Group | undefined {
  return t.groups
    .filter((g) => devices.every((d) => (kind === "device" ? g.members.includes(d.id) || g.members.includes(d.azureADDeviceId) : g.members.includes(d.userId))))
    .sort((a, b) => a.members.length - b.members.length)[0];
}

/** `chosen` is a repair somebody already picked: it stays available on days when nothing needs it. */
function drafts(t: Tenant, policyId: string, now: Forecast, chosen = ""): Draft[] {
  const out = conflictDrafts(t);
  const ca = t.conditionalAccessPolicies.find((p) => p.id === policyId);
  if (!ca) return out;
  const patch = (edit: (p: ConditionalAccessPolicy) => void): Edit => (x) => edit(x.conditionalAccessPolicies.find((p) => p.id === policyId)!);
  const controls = ca.grantControls?.builtInControls ?? [];
  const phones = [...now.locked, ...now.partial].filter((p) => p.paths.some((x) => x.blocked && x.cause === "unmanaged-phone"));
  if ((phones.length || chosen === "app-protection") && !controls.includes("compliantApplication") && (ca.grantControls?.operator === "OR" || controls.length === 1)) {
    out.push({
      id: "app-protection",
      kind: "app-protection",
      title: "Accept an app protection policy instead of a compliant device",
      why: `${plural(phones.length, "person signs", "people sign")} in from a phone that is not enrolled. With an app protection policy the company data stays in the managed apps.`,
      cost: "Those phones stay unmanaged. Only the apps can be wiped, not the device.",
      causes: ["unmanaged-phone"],
      edit: patch((p) => {
        p.grantControls!.builtInControls.push("compliantApplication");
        p.grantControls!.operator = "OR";
      }),
    });
  }
  const emergency = emergencyInScope(t, policyId);
  if (emergency.length) {
    out.push({
      id: "emergency",
      kind: "emergency",
      title: `Exclude ${emergency.map((u) => u.userPrincipalName).join(", ")}`,
      why: "An emergency account has to get in when device compliance itself is broken.",
      cost: "Watch its sign-ins with an alert.",
      causes: ["unmanaged-pc"],
      edit: patch((p) => {
        p.conditions.users.excludeUsers = [...(p.conditions.users.excludeUsers ?? []), ...emergency.map((u) => u.id)];
      }),
    });
  }
  for (const c of t.deviceCompliancePolicies) {
    const failing = new Set([...now.locked, ...now.partial].flatMap((p) => p.paths).filter((x) => x.blocked && x.failures.some((f) => f.policy?.id === c.id)).map((x) => x.device!.id));
    if (!failing.size && !chosen.startsWith(`grace:${c.id}:`)) continue;
    for (const days of GRACE_DAYS.filter((d) => d * 24 > graceHours(c))) {
      out.push({
        id: `grace:${c.id}:${days}`,
        kind: "grace",
        title: `Give "${c.displayName}" ${days} days of grace`,
        why: "Failing devices count as compliant until grace ends. It runs from the day the policy was created, not from today.",
        cost: `${plural(failing.size, "failing device")} ${failing.size === 1 ? "keeps" : "keep"} access until ${date(Date.parse(c.createdDateTime) + days * dayAfter("1970-01-01T00:00:00Z", 1))}.`,
        causes: ["profile-conflict", "encryption-pending", "encryption-not-set", "not-syncing", "os-version", "jailbroken"],
        edit: (x) => {
          const p = x.deviceCompliancePolicies.find((q) => q.id === c.id)!;
          const blocks = p.scheduledActionsForRule.flatMap((r) => r.scheduledActionConfigurations).filter((a) => a.actionType === "block");
          if (blocks.length) blocks.forEach((a) => (a.gracePeriodHours = days * 24));
          else p.scheduledActionsForRule = [{ ruleName: "PasswordRequired", scheduledActionConfigurations: [{ actionType: "block", gracePeriodHours: days * 24 }] }];
        },
      });
    }
  }
  for (const user of t.users.filter((u) => chosen === `exclude:${u.id}`)) {
    out.push({
      id: `exclude:${user.id}`,
      kind: "exclude",
      title: `Leave ${user.displayName} out of the policy`,
      why: "Buys time for one account.",
      cost: "This account can sign in from any device until it is put back.",
      causes: [],
      edit: patch((p) => {
        p.conditions.users.excludeUsers = [...(p.conditions.users.excludeUsers ?? []), user.id];
      }),
    });
  }
  return out;
}

export function emergencyInScope(t: Tenant, policyId: string) {
  const u = t.conditionalAccessPolicies.find((p) => p.id === policyId)?.conditions.users;
  const targeted = (id: string) => u?.includeUsers?.includes("All") || u?.includeUsers?.includes(id) || t.groups.some((g) => u?.includeGroups?.includes(g.id) && g.members.includes(id));
  const out = (id: string) => u?.excludeUsers?.includes(id) || t.groups.some((g) => u?.excludeGroups?.includes(g.id) && g.members.includes(id));
  return u ? t.users.filter((x) => (EMERGENCY.test(x.displayName) || EMERGENCY.test(x.userPrincipalName)) && targeted(x.id) && !out(x.id)) : [];
}

function edited(t: Tenant, edit: Edit): Tenant {
  // Only the policies are ever edited, so the large lists can be shared.
  const copy: Tenant = { ...t, ...structuredClone({ configurationPolicies: t.configurationPolicies, deviceCompliancePolicies: t.deviceCompliancePolicies, conditionalAccessPolicies: t.conditionalAccessPolicies }) };
  edit(copy);
  return copy;
}

/** Repairs for what is blocked now, each tried on a copy. */
export function fixesFor(t: Tenant, policyId: string, day: number): Fix[] {
  const now = forecast(t, policyId, day);
  return drafts(t, policyId, now)
    .map(({ edit, ...fix }) => ({ ...fix, lockedAfter: forecast(edited(t, edit), policyId, day).locked.length }));
}

/** Applies repairs in order from the untouched export, so taking one back is leaving it out. */
export function replay(t: Tenant, policyId: string, day: number, ids: string[]): { tenant: Tenant; done: Omit<Fix, "lockedAfter">[] } {
  let tenant = t;
  const done: Omit<Fix, "lockedAfter">[] = [];
  for (const id of ids) {
    const draft = drafts(tenant, policyId, forecast(tenant, policyId, day), id).find((d) => d.id === id);
    if (!draft) continue;
    const { edit, ...fix } = draft;
    done.push(fix);
    tenant = edited(tenant, edit);
  }
  return { tenant, done };
}
