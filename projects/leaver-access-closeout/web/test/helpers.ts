import { analyse, emptyDesk, loadFile, type Desk, type LeaverView, type Path } from "../src/lib/desk";
import { parseWhen } from "../src/lib/dates";
import type { SystemId } from "../src/lib/systems";

export const at = (s: string) => parseWhen(s)!;

const HEAD: Record<SystemId, string> = {
  hr: "Employee ID,Legal First Name,Preferred First Name,Last Name,Work Email,Personal Email,Status,Leave Type,Last Day,Ticket,Ticket Status",
  entra: "userPrincipalName,displayName,id,accountEnabled",
  google: "First Name [Required],Last Name [Required],Email Address [Required],Status [READ ONLY],Last Sign In [READ ONLY]",
  forwards: "User,forwardEnabled,forwardTo",
  grants: "user,clientId,displayText",
  slack: "username,email,status,has-2fa,has-sso,userid,fullname",
  care: "Username,Display Name,Email,Role,Status,Login Method,MFA,Last Login",
  devices: "Device ID,Device name,Last check-in,Ownership,Device state,Encrypted,Primary user UPN",
  shared: "Login,System,Known By,Last Changed,Reaches Member Records",
  jobs: "Job,System,Runs As,Reaches Member Records,If It Stops",
};

export const csv = (sys: SystemId, ...lines: string[]) => [HEAD[sys], ...lines].join("\n");

/** Kim left Fri 6 Nov 2026 17:00. Lee and Max are staff. Unless said otherwise exports are from Mon 9 Nov 08:00. */
export const KIM = "E1,Kimberly,Kim,Rowe,kim@x.example,kim.home@y.example,Terminated,Voluntary,2026-11-06 17:00,T-1,Closed";
export const LEE = "E2,Lee,,Park,lee@x.example,,Active,,,,";
export const MAX = "E3,Max,,Ode,max@x.example,,Active,,,,";

export function desk(files: Partial<Record<SystemId, string[]>>, taken = "2026-11-09 08:00", asOf = "2026-11-09 09:00"): Desk {
  let d = { ...emptyDesk("sample"), asOf: at(asOf) };
  for (const [sys, lines] of Object.entries({ hr: [KIM, LEE, MAX], ...files }) as [SystemId, string[]][])
    d = put(d, sys, lines, taken);
  return d;
}
export const put = (d: Desk, sys: SystemId, lines: string[], taken: string) =>
  loadFile(d, sys, { name: `${sys}.csv`, text: csv(sys, ...lines), takenAt: at(taken) });

export const view = (d: Desk, id = "E1"): LeaverView => analyse(d).leavers.find((l) => l.person.id === id)!;
export const path = (d: Desk, pathId: string, id = "E1"): Path | undefined => view(d, id).paths.find((p) => p.id === pathId);
