import type { Tenant } from "./graph";

export interface Request { note: string; method: "POST" | "PATCH" | "PUT"; url: string; body: unknown }
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** The Graph requests that turn the export into the repaired tenant, and the ones that undo them in reverse. */
export function changeSet(before: Tenant, after: Tenant, policyId: string): { forward: Request[]; back: Request[] } {
  const forward: Request[] = [];
  const back: Request[] = [];
  const add = (make: (t: Tenant) => Request) => {
    forward.push(make(after));
    back.unshift(make(before));
  };
  for (const { id, name } of before.configurationPolicies) {
    const get = (t: Tenant) => t.configurationPolicies.find((p) => p.id === id)!;
    if (!same(get(before).assignments, get(after).assignments)) {
      add((t) => ({ note: `Assignments of "${name}" (this call replaces the whole list)`, method: "POST", url: `/beta/deviceManagement/configurationPolicies/${id}/assign`, body: { assignments: get(t).assignments } }));
    }
    if (!same(get(before).settings, get(after).settings)) {
      add((t) => {
        const { id: _id, assignments: _a, ...body } = get(t);
        return { note: `Settings of "${name}" (this call replaces the whole profile)`, method: "PUT", url: `/beta/deviceManagement/configurationPolicies/${id}`, body };
      });
    }
  }
  for (const { id, displayName } of before.deviceCompliancePolicies) {
    const get = (t: Tenant) => t.deviceCompliancePolicies.find((p) => p.id === id)!.scheduledActionsForRule;
    if (!same(get(before), get(after))) {
      add((t) => ({ note: `Grace period of "${displayName}"`, method: "POST", url: `/v1.0/deviceManagement/deviceCompliancePolicies/${id}/scheduleActionsForRules`, body: { deviceComplianceScheduledActionForRules: get(t) } }));
    }
  }
  const ca = (t: Tenant) => t.conditionalAccessPolicies.find((p) => p.id === policyId)!;
  const url = `/v1.0/identity/conditionalAccess/policies/${policyId}`;
  if (!same(ca(before).conditions.users, ca(after).conditions.users)) {
    add((t) => ({ note: "Who the policy applies to", method: "PATCH", url, body: { conditions: { users: ca(t).conditions.users } } }));
  }
  if (!same(ca(before).grantControls, ca(after).grantControls)) {
    add((t) => ({ note: "What the policy accepts", method: "PATCH", url, body: { grantControls: ca(t).grantControls } }));
  }
  forward.push({ note: "Last, on the chosen day: switch the policy on", method: "PATCH", url, body: { state: "enabled" } });
  back.unshift({ note: "First: put the policy back as it was", method: "PATCH", url, body: { state: ca(before).state } });
  return { forward, back };
}

export const asText = (requests: Request[]) => requests.map((r, i) => `# ${i + 1}. ${r.note}\n${r.method} https://graph.microsoft.com${r.url}\n${JSON.stringify(r.body, null, 2)}`).join("\n\n");
