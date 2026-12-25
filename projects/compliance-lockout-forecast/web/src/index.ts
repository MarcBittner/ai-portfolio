import { platformOf, type Group, type ManagedDevice, type SignIn, type Tenant } from "./graph";

/** Lookups built once for each list. The lists are never edited in place, so a list is its own cache key. */
function once<K extends object, V>(make: (key: K) => V): (key: K) => V {
  const cache = new WeakMap<K, V>();
  return (key) => {
    let value = cache.get(key);
    if (value === undefined) cache.set(key, (value = make(key)));
    return value;
  };
}

export const memberSet = once((members: string[]) => new Set(members));
export const groupById = once((groups: Group[]) => new Map(groups.map((g) => [g.id, g])));
export const deviceByEntraId = once((devices: ManagedDevice[]) => new Map(devices.map((d) => [d.azureADDeviceId, d])));
const ownedPlatforms = once((devices: ManagedDevice[]) => new Set(devices.map((d) => `${d.userId}|${platformOf(d.operatingSystem)}`)));
export const owns = (t: Tenant, userId: string, platform: string) => ownedPlatforms(t.managedDevices).has(`${userId}|${platform}`);
const protectedApps = once((list: Tenant["managedAppRegistrations"]) => new Set(list.map((r) => `${r.userId}|${r.platform}`)));
export const hasProtectedApps = (t: Tenant, userId: string, platform: string) => protectedApps(t.managedAppRegistrations).has(`${userId}|${platform}`);

/** The same person, device, client and app only has to be judged once. */
export const distinctSignIns = once((signIns: SignIn[]) => {
  const out = new Map<string, SignIn>();
  for (const s of signIns) {
    const d = s.deviceDetail;
    const key = [s.userId, d.deviceId, platformOf(d.operatingSystem), d.browser, d.trustType, s.clientAppUsed, s.resourceId].join("|");
    if (!out.has(key)) out.set(key, s);
  }
  return [...out.values()];
});
