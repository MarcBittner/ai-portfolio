import { describe, expect, it } from "vitest";
import { applied, conflicts } from "./assign";
import { compareVersions, deviceState } from "./compliance";
import { forecast, personPaths } from "./forecast";
import { fixesFor, replay, type Fix } from "./fixes";
import { ENCRYPT, T_ALL_DEVICES, T_ALL_USERS, T_EXCLUDE, T_GROUP, WARNING, type ConditionalAccessPolicy, type Tenant } from "./graph";
import { changeSet } from "./changes";
import { decide } from "./decide";
import { replaceSection } from "./parse";
import { sample } from "./sample";

const applyFix = (t: Tenant, fix: Fix) => replay(t, t.conditionalAccessPolicies[0].id, 4, [fix.id]).tenant;
const M365 = "00000002-0000-0ff1-ce00-000000000000";

/** One person, one unencrypted PC, two profiles that disagree. Small enough to check by eye. */
function small(edit: (t: Tenant) => void = () => {}): Tenant {
  const t: Tenant = {
    asOf: "2027-03-11T08:00:00Z",
    settings: { secureByDefault: false, deviceComplianceCheckinThresholdDays: 30 },
    users: [
      { id: "u1", userPrincipalName: "one@example.com", displayName: "One" },
      { id: "u2", userPrincipalName: "two@example.com", displayName: "Two" },
    ],
    groups: [
      { id: "g-users", displayName: "Ring people", members: ["u1"] },
      { id: "g-pcs", displayName: "Ring PCs", members: ["d1"] },
    ],
    managedDevices: [
      { id: "d1", azureADDeviceId: "aad1", deviceName: "PC-1", operatingSystem: "Windows", osVersion: "10.0.26100.1", isEncrypted: false, lastSyncDateTime: "2027-03-11T06:00:00Z", enrolledDateTime: "2026-01-01T00:00:00Z", userId: "u1" },
    ],
    configurationPolicies: [
      { id: "old", name: "Old baseline", settings: [setting(WARNING, 1)], assignments: [{ target: { "@odata.type": T_ALL_DEVICES } }] },
      { id: "new", name: "Silent encryption", settings: [setting(ENCRYPT, 1), setting(WARNING, 0)], assignments: [{ target: { "@odata.type": T_GROUP, groupId: "g-users" } }] },
    ],
    deviceCompliancePolicies: [
      { "@odata.type": "#microsoft.graph.windows10CompliancePolicy", id: "c1", displayName: "Windows", createdDateTime: "2027-03-09T08:00:00Z", bitLockerEnabled: true, assignments: [{ target: { "@odata.type": T_ALL_USERS } }], scheduledActionsForRule: [{ ruleName: "PasswordRequired", scheduledActionConfigurations: [{ actionType: "block", gracePeriodHours: 0 }] }] },
    ],
    conditionalAccessPolicies: [ca()],
    managedAppRegistrations: [],
    signIns: [{ id: "s1", createdDateTime: "2027-03-10T08:00:00Z", userId: "u1", resourceId: M365, resourceDisplayName: "Office 365 Exchange Online", clientAppUsed: "Mobile Apps and Desktop clients", deviceDetail: { deviceId: "aad1", operatingSystem: "Windows10" } }],
  };
  edit(t);
  return t;
}
function setting(id: string, n: number) {
  return { settingInstance: { settingDefinitionId: id, choiceSettingValue: { value: `${id}_${n}` } } };
}
function ca(edit: Partial<ConditionalAccessPolicy> = {}): ConditionalAccessPolicy {
  return { id: "ca1", displayName: "Require compliant device", state: "enabledForReportingButNotEnforced", conditions: { users: { includeUsers: ["All"], excludeUsers: [], includeGroups: [], excludeGroups: [] }, applications: { includeApplications: ["Office365"], excludeApplications: [] }, clientAppTypes: ["all"] }, grantControls: { operator: "OR", builtInControls: ["compliantDevice"] }, ...edit };
}
const exclude = (groupId: string) => ({ target: { "@odata.type": T_EXCLUDE, groupId } });

describe("assignments", () => {
  it("does not count on a user group excluded from a device assignment", () => {
    const t = small((x) => x.configurationPolicies[0].assignments.push(exclude("g-users")));
    const a = applied(t, t.configurationPolicies[0].assignments, t.managedDevices[0]);
    expect(a.applies).toBe(true);
    expect(a.ignored).toEqual(["g-users"]);
  });
  it("honours an exclusion of the same kind", () => {
    const t = small((x) => x.configurationPolicies[0].assignments.push(exclude("g-pcs")));
    expect(applied(t, t.configurationPolicies[0].assignments, t.managedDevices[0]).applies).toBe(false);
  });
  it("finds two profiles that disagree on one setting, and not two that agree", () => {
    const t = small();
    expect(conflicts(t, t.managedDevices[0]).map((c) => c.setting)).toEqual([WARNING]);
    t.configurationPolicies[0].settings = [setting(WARNING, 0)];
    expect(conflicts(t, t.managedDevices[0])).toEqual([]);
  });
});

describe("device state on a day", () => {
  it("a conflict keeps the disk unencrypted for good", () => {
    const t = small();
    expect(deviceState(t, t.managedDevices[0], 14).compliant).toBe(false);
    expect(deviceState(t, t.managedDevices[0], 14).failures[0].cause).toBe("profile-conflict");
  });
  it("without the conflict the disk is encrypted two days later", () => {
    const t = small((x) => x.configurationPolicies.shift());
    expect(deviceState(t, t.managedDevices[0], 1).compliant).toBe(false);
    expect(deviceState(t, t.managedDevices[0], 2).compliant).toBe(true);
  });
  it("a PC that stopped syncing does not pick the repair up", () => {
    const t = small((x) => { x.configurationPolicies.shift(); x.managedDevices[0].lastSyncDateTime = "2027-03-05T06:00:00Z"; });
    expect(deviceState(t, t.managedDevices[0], 14).compliant).toBe(false);
  });
  it("counts grace from the day the policy existed, not from today", () => {
    // Created 9 March 08:00 with 7 days of grace: access holds until 16 March 08:00, which is day 5.
    const t = small((x) => (x.deviceCompliancePolicies[0].scheduledActionsForRule[0].scheduledActionConfigurations[0].gracePeriodHours = 168));
    expect(deviceState(t, t.managedDevices[0], 4)).toMatchObject({ compliant: true, inGrace: true });
    expect(deviceState(t, t.managedDevices[0], 5).compliant).toBe(false);
  });
  it("shows a lockout on the day it happens, whatever the hour of the export", () => {
    const t = small((x) => {
      x.asOf = "2027-03-11T06:10:00Z"; // earlier in the day than the hour grace ends
      x.deviceCompliancePolicies[0].scheduledActionsForRule[0].scheduledActionConfigurations[0].gracePeriodHours = 168;
    });
    expect(deviceState(t, t.managedDevices[0], 4).compliant).toBe(true);
    expect(deviceState(t, t.managedDevices[0], 5).compliant).toBe(false);
  });
  it("a device not heard from for longer than the validity period fails, grace or not", () => {
    const t = small((x) => {
      x.managedDevices[0].isEncrypted = true;
      x.managedDevices[0].lastSyncDateTime = "2027-02-12T08:00:00Z";
      x.deviceCompliancePolicies[0].scheduledActionsForRule[0].scheduledActionConfigurations[0].gracePeriodHours = 720;
    });
    expect(deviceState(t, t.managedDevices[0], 2).compliant).toBe(true);
    expect(deviceState(t, t.managedDevices[0], 3).failures[0].cause).toBe("not-seen");
  });
  it("a device without a policy follows the tenant setting", () => {
    const t = small((x) => (x.deviceCompliancePolicies = []));
    expect(deviceState(t, t.managedDevices[0], 0).compliant).toBe(true);
    t.settings.secureByDefault = true;
    expect(deviceState(t, t.managedDevices[0], 0).failures[0].cause).toBe("no-policy");
  });
  it("compares versions by number", () => {
    expect(compareVersions("10.0.26100.1", "10.0.9200")).toBeGreaterThan(0);
    expect(compareVersions("14.0", "14")).toBe(0);
  });
});

describe("sign-ins against the policies", () => {
  const verdict = (t: Tenant, day = 4) => forecast(t, "ca1", day);
  it("locks out the person whose only path is blocked", () => {
    expect(verdict(small()).locked.map((p) => p.user.id)).toEqual(["u1"]);
  });
  it("only takes one device away when another path still works", () => {
    const t = small((x) => {
      x.managedDevices.push({ ...x.managedDevices[0], id: "d2", azureADDeviceId: "aad2", deviceName: "PC-2", isEncrypted: true });
      x.signIns.push({ ...x.signIns[0], id: "s2", deviceDetail: { deviceId: "aad2", operatingSystem: "Windows10" } });
    });
    expect(verdict(t).locked).toEqual([]);
    expect(verdict(t).partial.map((p) => p.user.id)).toEqual(["u1"]);
  });
  it("lets an exclusion win over an inclusion", () => {
    const t = small((x) => x.conditionalAccessPolicies[0].conditions.users.excludeGroups!.push("g-users"));
    expect(verdict(t).locked).toEqual([]);
  });
  it("wants every control with AND and one of them with OR", () => {
    const controls = (operator: "AND" | "OR") => small((x) => {
      x.conditionalAccessPolicies = [ca({ grantControls: { operator, builtInControls: ["compliantDevice", "compliantApplication"] } })];
      x.signIns[0].deviceDetail = { deviceId: "", operatingSystem: "iOS 18" };
      x.managedAppRegistrations = [{ userId: "u1", platform: "iOS" }];
    });
    expect(verdict(controls("OR")).locked).toEqual([]);
    expect(verdict(controls("AND")).locked).toHaveLength(1);
  });
  it("names a browser that sent no device identity", () => {
    const t = small((x) => {
      x.managedDevices[0].isEncrypted = true;
      x.signIns[0].deviceDetail = { deviceId: "", operatingSystem: "Windows10", browser: "Firefox 135" };
    });
    expect(personPaths(t, "ca1", 4).get("u1")![0].cause).toBe("no-device-identity");
  });
  it("leaves other apps and other platforms alone", () => {
    expect(verdict(small((x) => (x.signIns[0].resourceId = "another-app"))).locked).toEqual([]);
    expect(verdict(small((x) => (x.conditionalAccessPolicies[0].conditions.platforms = { includePlatforms: ["iOS"] }))).locked).toEqual([]);
  });
  it("says what it cannot judge", () => {
    const t = small((x) => (x.conditionalAccessPolicies[0].conditions.locations = { includeLocations: ["All"] }));
    expect(verdict(t).notJudged.join(" ")).toContain("locations");
  });
});

describe("repairs", () => {
  it("replaces the exclusion that is not honoured with a device group that covers the same PCs", () => {
    const t = small((x) => x.configurationPolicies[0].assignments.push(exclude("g-users")));
    const fix = fixesFor(t, "ca1", 4).find((f) => f.kind === "conflict")!;
    expect(fix.lockedAfter).toBe(0);
    const after = applyFix(t, fix);
    expect(after.configurationPolicies[0].assignments.map((a) => a.target.groupId)).toEqual([undefined, "g-pcs"]);
    expect(forecast(after, "ca1", 1).locked).toHaveLength(1);
    expect(forecast(after, "ca1", 2).locked).toHaveLength(0);
    expect(t.configurationPolicies[0].assignments).toHaveLength(2);
  });
  it("takes the setting out of the profile that blocks encryption when no group covers the PCs", () => {
    const t = small((x) => x.groups.pop());
    const after = applyFix(t, fixesFor(t, "ca1", 4).find((f) => f.kind === "conflict")!);
    expect(after.configurationPolicies[0].settings).toEqual([]);
    expect(forecast(after, "ca1", 2).locked).toEqual([]);
  });
  it("keeps a chosen repair when the day moves to one that does not need it", () => {
    const week = small((x) => (x.deviceCompliancePolicies[0].scheduledActionsForRule[0].scheduledActionConfigurations[0].gracePeriodHours = 168));
    for (const day of [2, 6]) expect(forecast(replay(week, "ca1", day, ["grace:c1:14"]).tenant, "ca1", 6).locked).toEqual([]);
    expect(replay(week, "ca1", 2, ["exclude:u1"]).done).toHaveLength(1);
  });
  it("writes the requests that make the change and the ones that take it back", () => {
    const t = small((x) => x.configurationPolicies[0].assignments.push(exclude("g-users")));
    const fix = fixesFor(t, "ca1", 4).find((f) => f.kind === "conflict")!;
    const set = changeSet(t, replay(t, "ca1", 4, [fix.id]).tenant, "ca1");
    expect(set.forward[0]).toMatchObject({ method: "POST", url: "/beta/deviceManagement/configurationPolicies/old/assign" });
    expect(set.forward.at(-1)).toMatchObject({ method: "PATCH", body: { state: "enabled" } });
    expect(set.back[0]).toMatchObject({ body: { state: "enabledForReportingButNotEnforced" } });
    expect(JSON.stringify(set.back[1].body)).toContain("g-users");
  });
});

describe("the sample", () => {
  const t = sample();
  it("has the counts laid out in sample.ts", () => {
    const f = forecast(t, "ca-compliant", 4);
    expect(t.users).toHaveLength(240);
    // Ring 25, old Windows 9, no encryption profile 3, silent 5, phone only 6, browser only 2, rooms 3, emergency account 1.
    expect(f.locked).toHaveLength(54);
    // Ring with a phone 9, old Windows with a phone 3, personal phone beside a good PC 22, browser beside apps 2, old Macs beside a phone 2.
    expect(f.partial).toHaveLength(38);
  });
  it("is unlocked step by step by the offered repairs", () => {
    let now = t;
    const seen: number[] = [];
    for (const kind of ["conflict", "app-protection", "emergency"] as const) {
      now = applyFix(now, fixesFor(now, "ca-compliant", 4).find((f) => f.kind === kind)!);
      seen.push(forecast(now, "ca-compliant", 4).locked.length);
    }
    // Of the 25 ring people without a phone, 4 PCs do not sync and 2 also run an old Windows: 19 come back.
    // Of the 6 with only a phone, 5 have app protection.
    expect(seen).toEqual([35, 30, 29]);
  });
  it("only becomes a yes when the emergency account is safe and the help desk can cope", () => {
    const at = (ids: string[], capacity = 10) => decide(replay(t, "ca-compliant", 4, ids).tenant, "ca-compliant", 4, capacity);
    const repairs = ["conflict:profile-baseline-2023:group-ring-pcs", "app-protection", "emergency"];
    expect(at([]).level).toBe("no");
    expect(at(repairs)).toMatchObject({ level: "wait" });
    // Grace covers the 4 + 2 ring PCs, 9 old Windows PCs and 3 without a profile. 11 stay: silent 5, phone 1, browser 2, rooms 3.
    const grace = at([...repairs, "grace:compliance-windows:14"], 11);
    expect(grace.perDay[4]).toBe(11);
    // 9 March + 14 days is 23 March, day 12, and the 18 are back.
    expect(grace.laterDay).toBe(12);
    expect(grace.perDay[12]).toBe(29);
    // 11 is what the desk can take on the day, 29 is not: no plain yes.
    expect(grace).toMatchObject({ level: "wait", headline: "Ready for Mon 15 Mar, but only until Tue 23 Mar" });
    expect(at([...repairs, "grace:compliance-windows:14"], 29).level).toBe("go");
    expect(at(repairs, 29).level).toBe("go");
  });
});

describe("what must not turn into a false answer", () => {
  it("does not ask to exclude an emergency account that a pilot policy never targets", () => {
    const pilot = (extra: string[]) => small((x) => {
      x.users[1].displayName = "Break glass";
      x.conditionalAccessPolicies[0].conditions.users = { includeUsers: extra, includeGroups: ["g-users"] };
    });
    expect(decide(pilot([]), "ca1", 4, 10).level).toBe("go");
    expect(decide(pilot(["u2"]), "ca1", 4, 10).level).toBe("no");
  });
  it("gives no yes when no sign-in falls under the policy", () => {
    const t = small((x) => (x.conditionalAccessPolicies[0].conditions.users = { includeUsers: [], includeRoles: ["role"] }));
    expect(decide(t, "ca1", 4, 10)).toMatchObject({ level: "wait", headline: "No answer: no sign-in falls under this policy" });
    expect(forecast(t, "ca1", 4).notJudged.join(" ")).toContain("People it targets only that way are missing");
  });
  it("names an application filter it does not read", () => {
    const t = small((x) => (x.conditionalAccessPolicies[0].conditions.applications.applicationFilter = { mode: "include", rule: "x" }));
    expect(forecast(t, "ca1", 4).notJudged.join(" ")).toContain("applicationFilter");
  });
});

describe("a pasted export", () => {
  it("matches a device member by its device id, because its object id is in no Intune record", () => {
    const t = replaceSection(small(), "groups", '[{"id":"g-pcs","displayName":"PCs","members":[{"@odata.type":"#microsoft.graph.device","id":"object-1","deviceId":"aad1"}]}]');
    t.configurationPolicies[0].assignments.push(exclude("g-pcs"));
    expect(applied(t, t.configurationPolicies[0].assignments, t.managedDevices[0]).applies).toBe(false);
    expect(() => replaceSection(small(), "groups", '[{"id":"g","members":[{"@odata.type":"#microsoft.graph.device","id":"object-1"}]}]')).toThrow(/deviceId/);
  });
  it("leaves failed sign-ins out, because nobody got in that way", () => {
    const row = (id: string, errorCode: number) => ({ ...sample().signIns[0], id, status: { errorCode } });
    expect(replaceSection(sample(), "signIns", JSON.stringify([row("a", 0), row("b", 50126)])).signIns.map((s) => s.id)).toEqual(["a"]);
    expect(() => replaceSection(sample(), "signIns", JSON.stringify([row("b", 50126)]))).toThrow(/failed/);
  });
  it("reads the tenant settings that decide about devices without a policy", () => {
    const t = replaceSection(sample(), "settings", '{"settings":{"secureByDefault":false,"deviceComplianceCheckinThresholdDays":45}}');
    expect(t.settings).toEqual({ secureByDefault: false, deviceComplianceCheckinThresholdDays: 45 });
    expect(() => replaceSection(sample(), "settings", "{}")).toThrow(/secureByDefault/);
  });
  it("takes a Graph answer as it comes, with value wrappers and expanded members", () => {
    const t = replaceSection(sample(), "groups", '{"value":[{"id":"g","displayName":"G","members":[{"id":"user-001"}]}]}');
    expect(t.groups).toEqual([{ id: "g", displayName: "G", members: ["user-001"] }]);
  });
  it("names the row and the property that is missing", () => {
    expect(() => replaceSection(sample(), "managedDevices", '[{"id":"a"}]')).toThrow(/Row 1.*operatingSystem/);
    expect(() => replaceSection(sample(), "signIns", "[{]")).toThrow(/not valid JSON/);
    expect(() => replaceSection(sample(), "users", "[]")).toThrow(/at least one/);
    expect(() => replaceSection(sample(), "signIns", '[{"id":"s","userId":"u","createdDateTime":"soon","deviceDetail":{}}]')).toThrow(/createdDateTime/);
    expect(() => replaceSection(sample(), "conditionalAccessPolicies", '[{"id":"p","displayName":"P","state":"enabled","conditions":{}}]')).toThrow(/conditions/);
  });
  it("moves the clock to the newest row", () => {
    const device = { ...sample().managedDevices[0], lastSyncDateTime: "2027-04-01T10:00:00Z" };
    expect(replaceSection(sample(), "managedDevices", JSON.stringify([device])).asOf).toBe("2027-04-01T10:00:00.000Z");
  });
  it("keeps the clock when a list of the same export is loaded back", () => {
    const t = sample();
    expect(Date.parse(replaceSection(t, "signIns", JSON.stringify(t.signIns)).asOf)).toBe(Date.parse("2027-03-11T06:10:00Z"));
  });
  it("answers for 5,000 devices in a few seconds", () => {
    const t = sample();
    const big: Tenant = { ...t, managedDevices: [], signIns: [], users: [] };
    for (let i = 0; i < 5000; i++) {
      big.users.push({ ...t.users[0], id: `u${i}` });
      big.managedDevices.push({ ...t.managedDevices[i % 40], id: `d${i}`, azureADDeviceId: `e${i}`, userId: `u${i}` });
      for (let k = 0; k < 6; k++) big.signIns.push({ ...t.signIns[0], id: `${i}-${k}`, userId: `u${i}`, deviceDetail: { deviceId: `e${i}`, operatingSystem: "Windows10" } });
    }
    const start = performance.now();
    decide(big, "ca-compliant", 4, 10);
    fixesFor(big, "ca-compliant", 4);
    expect(performance.now() - start).toBeLessThan(5000);
  });
});
