// The part of the Microsoft Graph shapes this forecast reads. Property names are Graph's own.
export interface User { id: string; userPrincipalName: string; displayName: string }
export interface Group { id: string; displayName: string; members: string[] }
export interface ManagedDevice {
  id: string;
  azureADDeviceId: string;
  deviceName: string;
  operatingSystem: string;
  osVersion: string;
  isEncrypted: boolean;
  jailBroken?: string;
  lastSyncDateTime: string;
  enrolledDateTime: string;
  userId: string;
}
export interface Target { "@odata.type": string; groupId?: string }
export interface Assignment { target: Target }
export interface ConfigurationPolicy {
  id: string;
  name: string;
  settings: { settingInstance: { settingDefinitionId: string; choiceSettingValue?: { value: string } } }[];
  assignments: Assignment[];
}
export interface CompliancePolicy {
  "@odata.type": string;
  id: string;
  displayName: string;
  createdDateTime: string;
  assignments: Assignment[];
  scheduledActionsForRule: { ruleName: string | null; scheduledActionConfigurations: { actionType: string; gracePeriodHours: number }[] }[];
  [setting: string]: unknown;
}
export interface ConditionalAccessPolicy {
  id: string;
  displayName: string;
  state: "enabled" | "disabled" | "enabledForReportingButNotEnforced";
  conditions: {
    users: { includeUsers?: string[]; excludeUsers?: string[]; includeGroups?: string[]; excludeGroups?: string[]; [k: string]: unknown };
    applications: { includeApplications?: string[]; excludeApplications?: string[]; [k: string]: unknown };
    platforms?: { includePlatforms?: string[]; excludePlatforms?: string[] } | null;
    clientAppTypes?: string[];
    [k: string]: unknown;
  };
  grantControls: { operator: "AND" | "OR"; builtInControls: string[]; [k: string]: unknown } | null;
}
export interface SignIn {
  id: string;
  createdDateTime: string;
  userId: string;
  resourceId: string;
  resourceDisplayName: string;
  clientAppUsed: string;
  deviceDetail: { deviceId: string; operatingSystem: string; browser?: string; trustType?: string };
}
export interface Tenant {
  asOf: string;
  settings: { secureByDefault: boolean; deviceComplianceCheckinThresholdDays: number };
  users: User[];
  groups: Group[];
  managedDevices: ManagedDevice[];
  configurationPolicies: ConfigurationPolicy[];
  deviceCompliancePolicies: CompliancePolicy[];
  conditionalAccessPolicies: ConditionalAccessPolicy[];
  managedAppRegistrations: { userId: string; platform: string }[];
  signIns: SignIn[];
}

export const T_GROUP = "#microsoft.graph.groupAssignmentTarget";
export const T_EXCLUDE = "#microsoft.graph.exclusionGroupAssignmentTarget";
export const T_ALL_DEVICES = "#microsoft.graph.allDevicesAssignmentTarget";
export const T_ALL_USERS = "#microsoft.graph.allLicensedUsersAssignmentTarget";

export const ENCRYPT = "device_vendor_msft_bitlocker_requiredeviceencryption";
export const WARNING = "device_vendor_msft_bitlocker_allowwarningforotherdiskencryption";

export const DAY = 86_400_000;
export const dayAfter = (asOf: string, days: number) => Date.parse(asOf) + days * DAY;

export function platformOf(os: string): string {
  const s = os.toLowerCase();
  if (s.startsWith("windows")) return "windows";
  if (s.startsWith("mac")) return "macOS";
  if (s.startsWith("ios") || s.startsWith("ipad")) return "iOS";
  if (s.startsWith("android")) return "android";
  if (s.startsWith("linux")) return "linux";
  return "unknown";
}
