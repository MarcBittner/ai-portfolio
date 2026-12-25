import { DAY, type Tenant } from "./graph";

/** The lists a reader can replace with their own, and the Graph call that returns each one. */
export const SECTIONS = {
  conditionalAccessPolicies: "GET /v1.0/identity/conditionalAccess/policies",
  deviceCompliancePolicies: "GET /v1.0/deviceManagement/deviceCompliancePolicies?$expand=assignments,scheduledActionsForRule($expand=scheduledActionConfigurations)",
  configurationPolicies: "GET /beta/deviceManagement/configurationPolicies?$expand=assignments,settings",
  managedDevices: "GET /v1.0/deviceManagement/managedDevices",
  groups: "GET /v1.0/groups?$expand=members",
  users: "GET /v1.0/users?$select=id,displayName,userPrincipalName",
  signIns: "GET /v1.0/auditLogs/signIns",
  managedAppRegistrations: "GET /beta/deviceAppManagement/managedAppRegistrations",
  settings: "GET /v1.0/deviceManagement?$select=settings",
} as const;
export type Section = keyof typeof SECTIONS;
/** What to know about a call before trusting its answer. */
export const HINT: Partial<Record<Section, string>> = {
  groups: "Graph returns at most 20 members for a group this way. For larger groups, fetch /groups/{id}/members and put the rows into \"members\".",
  signIns: "This call returns interactive sign-ins only. An app that renews its access silently does not show up.",
  settings: "Decides whether a device without a compliance policy counts as compliant, and after how many silent days a device fails.",
};
export const MAX_ROWS = 50_000;
export const MAX_CHARS = 40_000_000;

type Row = Record<string, unknown>;
const isObject = (v: unknown): v is Row => typeof v === "object" && v !== null && !Array.isArray(v);

class RowError extends Error {}
const text = (r: Row, key: string, fallback?: string): string => {
  const v = r[key];
  if (typeof v === "string" && v !== "") return v;
  if (fallback !== undefined) return fallback;
  throw new RowError(`needs "${key}"`);
};
const time = (r: Row, key: string, fallback?: string) => {
  const v = text(r, key, fallback);
  if (Number.isNaN(Date.parse(v))) throw new RowError(`"${key}" is not a date`);
  return v;
};
const list = (r: Row, key: string, required = false): Row[] => {
  const v = r[key] ?? (required ? undefined : []);
  if (!Array.isArray(v) || !v.every(isObject)) throw new RowError(`needs "${key}" as a list`);
  return v;
};
const strings = (r: Row, key: string) => {
  const v = r[key];
  if (v != null && !(Array.isArray(v) && v.every((x) => typeof x === "string"))) throw new RowError(`"${key}" must be a list of text`);
};
const assignments = (r: Row) => {
  const rows = list(r, "assignments", true);
  if (!rows.every((a) => isObject(a.target) && typeof a.target["@odata.type"] === "string")) throw new RowError('has an assignment without a "target" of a known type');
  return rows;
};

/** Intune knows an Entra device by its deviceId. The id in a member row is another number that no Intune record holds. */
const member = (m: unknown) => {
  if (!isObject(m)) return m;
  if (typeof m.deviceId === "string") return m.deviceId;
  if (m["@odata.type"] === "#microsoft.graph.device") throw new RowError('has a device member without "deviceId"');
  return m.id;
};

const READ: Record<Exclude<Section, "settings">, (r: Row) => unknown> = {
  users: (r) => ({ id: text(r, "id"), displayName: text(r, "displayName", text(r, "id")), userPrincipalName: text(r, "userPrincipalName", text(r, "id")) }),
  groups: (r) => {
    const members = r.members ?? [];
    if (!Array.isArray(members)) throw new RowError('needs "members" as a list');
    const ids = members.map(member);
    if (!ids.every((m) => typeof m === "string")) throw new RowError('has a member without "id"');
    return { id: text(r, "id"), displayName: text(r, "displayName", text(r, "id")), members: ids };
  },
  managedDevices: (r) => ({
    id: text(r, "id"), azureADDeviceId: text(r, "azureADDeviceId", ""), deviceName: text(r, "deviceName", text(r, "id")),
    operatingSystem: text(r, "operatingSystem"), osVersion: text(r, "osVersion"), isEncrypted: r.isEncrypted === true, jailBroken: text(r, "jailBroken", "Unknown"),
    lastSyncDateTime: time(r, "lastSyncDateTime"), enrolledDateTime: time(r, "enrolledDateTime", "1970-01-01T00:00:00Z"), userId: text(r, "userId", ""),
  }),
  configurationPolicies: (r) => {
    text(r, "id");
    assignments(r);
    if (!list(r, "settings", true).every((s) => isObject(s.settingInstance) && typeof s.settingInstance.settingDefinitionId === "string")) throw new RowError('has a setting without "settingInstance"');
    return { ...r, name: text(r, "name", text(r, "id")) };
  },
  deviceCompliancePolicies: (r) => {
    text(r, "id");
    text(r, "@odata.type");
    time(r, "createdDateTime");
    assignments(r);
    for (const rule of list(r, "scheduledActionsForRule")) {
      if (!list(rule, "scheduledActionConfigurations").every((a) => typeof a.gracePeriodHours === "number")) throw new RowError('has an action without "gracePeriodHours"');
    }
    return { ...r, displayName: text(r, "displayName", text(r, "id")), scheduledActionsForRule: r.scheduledActionsForRule ?? [] };
  },
  conditionalAccessPolicies: (r) => {
    text(r, "id");
    text(r, "state");
    const c = r.conditions;
    if (!isObject(c) || !isObject(c.users) || !isObject(c.applications)) throw new RowError('needs "conditions" with "users" and "applications"');
    for (const key of ["includeUsers", "excludeUsers", "includeGroups", "excludeGroups"]) strings(c.users, key);
    for (const key of ["includeApplications", "excludeApplications"]) strings(c.applications, key);
    if (isObject(c.platforms)) for (const key of ["includePlatforms", "excludePlatforms"]) strings(c.platforms, key);
    strings(c, "clientAppTypes");
    const g = r.grantControls;
    if (g != null && (!isObject(g) || !Array.isArray(g.builtInControls))) throw new RowError('needs "grantControls" with "builtInControls"');
    return { ...r, grantControls: g ?? null, displayName: text(r, "displayName", text(r, "id")) };
  },
  signIns: (r) => {
    const d = r.deviceDetail;
    if (!isObject(d)) throw new RowError('needs "deviceDetail"');
    return {
      id: text(r, "id"), userId: text(r, "userId"), createdDateTime: time(r, "createdDateTime"), resourceId: text(r, "resourceId", ""),
      resourceDisplayName: text(r, "resourceDisplayName", "an app"), clientAppUsed: text(r, "clientAppUsed", ""),
      deviceDetail: { deviceId: text(d, "deviceId", ""), operatingSystem: text(d, "operatingSystem", ""), browser: text(d, "browser", ""), trustType: text(d, "trustType", "") },
    };
  },
  managedAppRegistrations: (r) => {
    const type = text(r, "@odata.type", "").toLowerCase();
    return { userId: text(r, "userId"), platform: text(r, "platform", type.includes("ios") ? "iOS" : type.includes("android") ? "android" : undefined) };
  },
};
const MAY_BE_EMPTY = new Set<Section>(["groups", "configurationPolicies", "deviceCompliancePolicies", "managedAppRegistrations"]);

/** Replaces one list of the tenant with pasted JSON, or says which row is wrong and why. */
export function replaceSection(t: Tenant, section: Section, json: string): Tenant {
  if (json.length > MAX_CHARS) throw new Error("That is more than 40 million characters. Export fewer days.");
  let data: unknown;
  try {
    data = JSON.parse(json);
  } catch {
    throw new Error("This is not valid JSON.");
  }
  if (section === "settings") {
    const s = isObject(data) && isObject(data.settings) ? data.settings : data;
    if (!isObject(s) || typeof s.secureByDefault !== "boolean" || typeof s.deviceComplianceCheckinThresholdDays !== "number") throw new Error('Needs "secureByDefault" as true or false and "deviceComplianceCheckinThresholdDays" as a number.');
    return { ...t, settings: { secureByDefault: s.secureByDefault, deviceComplianceCheckinThresholdDays: s.deviceComplianceCheckinThresholdDays } };
  }
  if (isObject(data) && Array.isArray(data.value)) data = data.value;
  if (!Array.isArray(data)) throw new Error('Paste a JSON list, or a Graph answer with "value".');
  if (!data.length && !MAY_BE_EMPTY.has(section)) throw new Error("Paste at least one row.");
  if (data.length > MAX_ROWS) throw new Error(`That is ${data.length.toLocaleString("en-US")} rows. The limit is ${MAX_ROWS.toLocaleString("en-US")}.`);
  if (section === "signIns" && data.length) {
    // Nobody got in with a failed sign-in, so it is no way in that the policy could take away.
    data = data.filter((r) => !(isObject(r) && isObject(r.status) && typeof r.status.errorCode === "number" && r.status.errorCode !== 0));
    if (!(data as unknown[]).length) throw new Error("Every sign-in in this list failed. Paste the successful ones.");
  }
  const rows = (data as unknown[]).map((r, i) => {
    if (!isObject(r)) throw new Error(`Row ${i + 1} is not an object.`);
    try {
      return READ[section](r);
    } catch (e) {
      if (e instanceof RowError) throw new Error(`Row ${i + 1} ${e.message}.`);
      throw e;
    }
  });
  const next = { ...t, [section]: rows } as Tenant;
  if (section === "managedDevices" || section === "signIns") {
    const latest = (times: string[]) => times.reduce((n, x) => Math.max(n, Date.parse(x)), 0);
    const synced = latest(next.managedDevices.map((d) => d.lastSyncDateTime));
    const signedIn = latest(next.signIns.map((r) => r.createdDateTime));
    // Lists of one export end within days of each other. Further apart, the other one is the sample's or an old one.
    const newest = Math.abs(synced - signedIn) <= 7 * DAY ? Math.max(synced, signedIn) : section === "managedDevices" ? synced : signedIn;
    next.asOf = new Date(newest).toISOString();
  }
  return next;
}
