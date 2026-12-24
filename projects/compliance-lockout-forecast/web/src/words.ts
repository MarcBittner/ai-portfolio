import { settingName } from "./fixes";
import type { Cause } from "./compliance";
import type { Path } from "./forecast";

export const CAUSE: Record<Cause, string> = {
  "profile-conflict": "Two Intune profiles disagree, so the disk is never encrypted",
  "encryption-pending": "Encryption has started but is not reported yet",
  "encryption-not-set": "No profile turns encryption on",
  "not-syncing": "The PC stopped syncing, so the repair cannot reach it",
  "os-version": "The operating system is below the minimum version",
  jailbroken: "The phone is jailbroken or rooted",
  "not-seen": "The device has not checked in for too long",
  "no-policy": "No compliance policy is assigned",
  "unmanaged-phone": "The phone or tablet is not enrolled",
  "unmanaged-pc": "The computer is not enrolled",
  "no-device-identity": "The browser does not tell Entra which device it runs on",
  "not-joined": "The computer is not hybrid joined",
  blocked: "The policy blocks access",
  other: "The policy's other requirement is not met",
};

export const ADVICE: Partial<Record<Cause, string>> = {
  "encryption-pending": "Wait two days after the profile change, or move the go-live day.",
  "encryption-not-set": "Assign the encryption profile to these PCs, or give them grace.",
  "not-syncing": "Ask these people to open Company Portal and press Sync.",
  "os-version": "Only an update helps. Grace buys the time for it.",
  "not-seen": "Grace does not help here. The device has to sync, or be enrolled again.",
  "no-device-identity": "Have them use Edge with the work account, or turn on Windows single sign-on in the other browser.",
  "unmanaged-pc": "Enrol the computer, or leave the account out.",
  "no-policy": "Assign a compliance policy for this platform.",
  "unmanaged-phone": "Enrol the device. A shared device such as a room panel needs that, because it has no personal managed apps.",
  jailbroken: "Replace or reset the phone.",
};

const short = (value: string) => value.slice(value.lastIndexOf("_") + 1);

/** The reasons behind one blocked way in, from the sign-in back to the setting that caused it. */
export function chain(p: Path, groupName: (id: string) => string): string[] {
  const out: string[] = [];
  const device = p.device?.deviceName;
  if (!p.device) {
    out.push(p.signIn.deviceDetail.browser ? `Signed in with ${p.signIn.deviceDetail.browser}. The sign-in names no device.` : "The sign-in names no enrolled device.");
  }
  if (p.blocked && p.cause && !p.failures.length) out.push(`${CAUSE[p.cause]}.`);
  for (const f of p.failures) {
    out.push(`${device} fails "${f.policy?.displayName ?? "device check-in"}". Wanted: ${f.check}. Found: ${f.found}.`);
    if (f.conflict) {
      out.push(`"${settingName(f.conflict.setting)}" is ${f.conflict.values.map((v) => `${short(v.value)} in "${v.policy.name}"`).join(" and ")}.`);
      for (const v of f.conflict.values) {
        for (const g of v.ignored) out.push(`"${v.policy.name}" excludes "${groupName(g)}", but that mixes a user group with a device assignment. Intune does not support it.`);
      }
    }
  }
  if (p.state?.inGrace) out.push(`Counted as compliant until grace ends on ${new Date(p.state.graceEnds!).toISOString().slice(0, 10)}.`);
  if (!p.blocked && !out.length) out.push("Passes.");
  return out;
}
