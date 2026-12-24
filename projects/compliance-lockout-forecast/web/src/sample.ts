import { ENCRYPT, T_ALL_DEVICES, T_ALL_USERS, T_EXCLUDE, T_GROUP, WARNING, type ManagedDevice, type SignIn, type Tenant } from "./graph";

const ASOF = "2027-03-11T08:00:00Z"; // a Thursday
const EXCHANGE = ["00000002-0000-0ff1-ce00-000000000000", "Office 365 Exchange Online"];
const TEAMS = ["cc15fd57-2c6c-4117-a88c-83b1d56b4bbe", "Microsoft Teams Services"];
const GOOD = "10.0.26100.3476";
const OLD = "10.0.22631.5039";
const APPS = "Mobile Apps and Desktop clients";

interface Pc { encrypted?: boolean; version?: string; sync?: string; mac?: boolean }

/** 240 invented accounts in groups small enough to count. Every number on the first screen comes from these rows. */
export function sample(): Tenant {
  const users: Tenant["users"] = [];
  const devices: ManagedDevice[] = [];
  const signIns: SignIn[] = [];
  const registrations: Tenant["managedAppRegistrations"] = [];
  const ringUsers: string[] = [];
  const ringPcs: string[] = [];
  let emergencyA = "";

  const account = (name: string, upn: string) => {
    const id = `user-${String(users.length + 1).padStart(3, "0")}`;
    users.push({ id, displayName: name, userPrincipalName: `${upn}@example.com` });
    return id;
  };
  const signIn = (userId: string, deviceId: string, os: string, client: string, [resourceId, resourceDisplayName]: string[], browser = "") => {
    const n = signIns.length;
    const at = new Date(Date.parse(ASOF) - (1 + (n % 9)) * 86_400_000 + (n % 7) * 3_600_000).toISOString();
    signIns.push({ id: `signin-${n + 1}`, createdDateTime: at, userId, resourceId, resourceDisplayName, clientAppUsed: client, deviceDetail: { deviceId, operatingSystem: os, browser, trustType: deviceId ? "Azure AD joined" : "" } });
  };
  const device = (userId: string, prefix: string, os: string, osVersion: string, isEncrypted: boolean, sync: string) => {
    const n = String(devices.length + 1).padStart(4, "0");
    const d: ManagedDevice = { id: `device-${n}`, azureADDeviceId: `entra-${n}`, deviceName: `${prefix}-${n}`, operatingSystem: os, osVersion, isEncrypted, jailBroken: "Unknown", lastSyncDateTime: sync, enrolledDateTime: "2026-02-02T09:00:00Z", userId };
    devices.push(d);
    return d;
  };
  const pc = (userId: string, { encrypted = true, version = GOOD, sync = "2027-03-11T06:10:00Z", mac = false }: Pc = {}, use = true) => {
    const d = mac ? device(userId, "MAC", "macOS", version, encrypted, sync) : device(userId, "PC", "Windows", version, encrypted, sync);
    if (use) {
      signIn(userId, d.azureADDeviceId, mac ? "MacOs" : "Windows10", APPS, EXCHANGE);
      signIn(userId, d.azureADDeviceId, mac ? "MacOs" : "Windows10", APPS, TEAMS);
    }
    return d;
  };
  const companyPhone = (userId: string) => {
    const d = device(userId, "IPHONE", "iOS", "18.3.1", true, "2027-03-11T05:40:00Z");
    signIn(userId, d.azureADDeviceId, "Ios 18.3", APPS, EXCHANGE);
  };
  const ownPhone = (userId: string, protectedApps: boolean, android = false) => {
    signIn(userId, "", android ? "Android 15" : "Ios 18.3", APPS, EXCHANGE);
    if (protectedApps) registrations.push({ userId, platform: android ? "android" : "iOS" });
  };
  const people = (count: number, team: string, each: (userId: string, i: number) => void, from = 1) => {
    for (let i = 0; i < count; i++) {
      const n = String(from + i).padStart(2, "0");
      each(account(`${team} ${n}`, `${team.toLowerCase().replace(/ /g, "-")}-${n}`), i);
    }
  };

  // Encryption ring: 34 unencrypted PCs. 25 have no other way in. Of those, 4 do not sync and 2 run an old Windows.
  people(34, "Finance", (u, i) => {
    const d = pc(u, { encrypted: false, sync: i < 4 ? "2027-03-05T09:00:00Z" : undefined, version: i === 4 || i === 5 ? OLD : GOOD });
    ringUsers.push(u);
    ringPcs.push(d.azureADDeviceId);
    if (i >= 25) companyPhone(u);
  });
  // Encrypted, but on a Windows version below the minimum. 3 also have a company phone.
  people(12, "Warehouse", (u, i) => {
    pc(u, { version: OLD });
    if (i >= 9) companyPhone(u);
  });
  // Unencrypted and outside the ring, so no profile turns encryption on.
  people(3, "Legal", (u) => void pc(u, { encrypted: false }));
  // Used every day, but the PC has not checked in with Intune since early February.
  people(5, "Field service", (u) => void pc(u, { sync: "2027-02-05T09:00:00Z" }));
  // A good PC and a personal phone. 19 of the 22 phones have managed apps.
  people(22, "Sales", (u, i) => {
    pc(u);
    ownPhone(u, i < 19, i % 3 === 0);
  });
  // Only a personal phone. 5 of the 6 have managed apps.
  people(6, "Store", (u, i) => ownPhone(u, i < 5, i % 2 === 0));
  // A good PC, but a browser that does not tell Entra which device it runs on. 2 of the 4 use nothing else.
  people(4, "Design", (u, i) => {
    pc(u, {}, i >= 2);
    signIn(u, "", "Windows10", "Browser", EXCHANGE, "Firefox 135.0");
  });
  people(3, "Meeting room", (u) => signIn(u, "", "Android 13", APPS, TEAMS));
  emergencyA = account("Emergency access A", "emergency-a");
  signIn(emergencyA, "", "Windows10", "Browser", EXCHANGE, "Edge 134.0");
  signIn(account("Emergency access B", "emergency-b"), "", "Windows10", "Browser", EXCHANGE, "Edge 134.0");
  // Old Macs beside a company phone, then everyone who is fine.
  people(2, "Marketing", (u) => {
    pc(u, { mac: true, version: "14.7.4" });
    companyPhone(u);
  });
  people(13, "Marketing", (u) => void pc(u, { mac: true, version: "15.3.1" }), 3);
  people(134, "Operations", (u) => void pc(u));

  const choice = (id: string, n: number) => ({ settingInstance: { settingDefinitionId: id, choiceSettingValue: { value: `${id}_${n}` } } });
  const noGrace = [{ ruleName: "PasswordRequired", scheduledActionConfigurations: [{ actionType: "block", gracePeriodHours: 0 }] }];
  const everyone = [{ target: { "@odata.type": T_ALL_USERS } }];
  return {
    asOf: ASOF,
    settings: { secureByDefault: true, deviceComplianceCheckinThresholdDays: 30 },
    users,
    groups: [
      { id: "group-ring-people", displayName: "Encryption ring - people", members: ringUsers },
      { id: "group-ring-pcs", displayName: "Encryption ring - PCs", members: ringPcs },
      { id: "group-ca-exclusions", displayName: "Conditional Access exclusions", members: [emergencyA] },
    ],
    managedDevices: devices,
    configurationPolicies: [
      {
        id: "profile-baseline-2023",
        name: "Windows baseline 2023",
        settings: [choice(WARNING, 1), choice("device_vendor_msft_policy_config_smartscreen_enablesmartscreeninshell", 1), choice("device_vendor_msft_policy_config_defender_allowrealtimemonitoring", 1)],
        assignments: [{ target: { "@odata.type": T_ALL_DEVICES } }, { target: { "@odata.type": T_EXCLUDE, groupId: "group-ring-people" } }],
      },
      {
        id: "profile-silent-bitlocker",
        name: "BitLocker silent encryption",
        settings: [choice(ENCRYPT, 1), choice(WARNING, 0)],
        assignments: [{ target: { "@odata.type": T_GROUP, groupId: "group-ring-people" } }],
      },
    ],
    deviceCompliancePolicies: [
      { "@odata.type": "#microsoft.graph.windows10CompliancePolicy", id: "compliance-windows", displayName: "Windows compliance", createdDateTime: "2027-03-09T08:00:00Z", bitLockerEnabled: true, secureBootEnabled: true, osMinimumVersion: "10.0.26100.0", assignments: everyone, scheduledActionsForRule: structuredClone(noGrace) },
      { "@odata.type": "#microsoft.graph.macOSCompliancePolicy", id: "compliance-mac", displayName: "Mac compliance", createdDateTime: "2027-03-09T08:00:00Z", storageRequireEncryption: true, osMinimumVersion: "15.0", assignments: everyone, scheduledActionsForRule: structuredClone(noGrace) },
      { "@odata.type": "#microsoft.graph.iosCompliancePolicy", id: "compliance-ios", displayName: "iPhone compliance", createdDateTime: "2027-03-09T08:00:00Z", securityBlockJailbrokenDevices: true, osMinimumVersion: "17.0", assignments: everyone, scheduledActionsForRule: structuredClone(noGrace) },
    ],
    conditionalAccessPolicies: [
      {
        id: "ca-compliant",
        displayName: "Require compliant device for Microsoft 365",
        state: "enabledForReportingButNotEnforced",
        conditions: { users: { includeUsers: ["All"], excludeUsers: [], includeGroups: [], excludeGroups: ["group-ca-exclusions"] }, applications: { includeApplications: ["Office365"], excludeApplications: [] }, clientAppTypes: ["all"] },
        grantControls: { operator: "OR", builtInControls: ["compliantDevice"] },
      },
    ],
    managedAppRegistrations: registrations,
    signIns,
  };
}
