import { T_ALL_DEVICES, T_ALL_USERS, T_EXCLUDE, T_GROUP, platformOf, type Assignment, type ConfigurationPolicy, type Group, type ManagedDevice, type Tenant } from "./graph";
import { groupById, memberSet } from "./index";

export type Kind = "user" | "device";

const isDeviceIn = (g: Group, d: ManagedDevice) => memberSet(g.members).has(d.id) || memberSet(g.members).has(d.azureADDeviceId);

/** How a group reaches this device: through its primary user, or as a device. */
function reach(g: Group | undefined, d: ManagedDevice): Kind | null {
  if (!g) return null;
  if (isDeviceIn(g, d)) return "device";
  return d.userId && memberSet(g.members).has(d.userId) ? "user" : null;
}

export interface Applied { applies: boolean; via: Kind[]; ignored: string[] }

/**
 * Exclusion beats inclusion, but only between groups of the same kind. Intune does not support taking a user group
 * out of a device assignment or the other way round, so such an exclusion is reported and not counted on.
 */
export function applied(t: Tenant, assignments: Assignment[], d: ManagedDevice): Applied {
  const group = (id?: string) => groupById(t.groups).get(id ?? "");
  const via = new Set<Kind>();
  for (const { target } of assignments) {
    const type = target["@odata.type"];
    if (type === T_ALL_DEVICES) via.add("device");
    else if (type === T_ALL_USERS && d.userId) via.add("user");
    else if (type === T_GROUP) {
      const kind = reach(group(target.groupId), d);
      if (kind) via.add(kind);
    }
  }
  const ignored: string[] = [];
  let excluded = false;
  for (const { target } of assignments) {
    if (target["@odata.type"] !== T_EXCLUDE) continue;
    const kind = reach(group(target.groupId), d);
    if (!kind || via.size === 0) continue;
    if ([...via].every((v) => v === kind)) excluded = true;
    else ignored.push(target.groupId!);
  }
  return { applies: via.size > 0 && !excluded, via: [...via], ignored };
}

export interface Conflict { setting: string; values: { policy: ConfigurationPolicy; value: string; ignored: string[] }[] }

function settingValues(t: Tenant, d: ManagedDevice): Map<string, Conflict["values"]> {
  const out = new Map<string, Conflict["values"]>();
  if (platformOf(d.operatingSystem) !== "windows") return out;
  for (const policy of t.configurationPolicies) {
    const a = applied(t, policy.assignments, d);
    if (!a.applies) continue;
    for (const { settingInstance: s } of policy.settings) {
      if (!s.choiceSettingValue) continue;
      const list = out.get(s.settingDefinitionId) ?? [];
      list.push({ policy, value: s.choiceSettingValue.value, ignored: a.ignored });
      out.set(s.settingDefinitionId, list);
    }
  }
  return out;
}

/** Settings that two profiles give this device with different values. */
export function conflicts(t: Tenant, d: ManagedDevice): Conflict[] {
  return [...settingValues(t, d)]
    .filter(([, values]) => new Set(values.map((v) => v.value)).size > 1)
    .map(([setting, values]) => ({ setting, values }));
}

/** The one value a device ends up with, or undefined when nothing sets it or two profiles disagree. */
export function effective(t: Tenant, d: ManagedDevice, setting: string): string | undefined {
  const values = settingValues(t, d).get(setting) ?? [];
  return new Set(values.map((v) => v.value)).size === 1 ? values[0].value : undefined;
}
