import type { Way } from "./types";

const way = (w: Partial<Way> & Pick<Way, "id" | "name" | "kind">): Way => ({
  records: 0, signIn: null, removal: "none", removalMinutes: 0, sessionMinutes: null, handsOn: null, closesWith: null,
  onlineIn: null, handover: null, tool: "manual", step: "", later: "", onChecklist: false, ...w,
});

const DAY = 1440;

const NAVIGATOR: Way[] = [
  way({ id: "entra", name: "Microsoft Entra account", kind: "identity", handsOn: 3, tool: "entra", onChecklist: true,
    step: "Block sign-in and revoke sessions" }),
  way({ id: "m365", name: "Microsoft 365 mail and files", kind: "app", records: 140, signIn: "sso", sessionMinutes: 15,
    later: "Keep the Microsoft licence until the mailbox is a shared mailbox. Without a licence the mailbox is deleted after 30 days." }),
  way({ id: "care", name: "Care record", kind: "app", records: 1900, signIn: "sso", removal: "removes", removalMinutes: 40,
    sessionMinutes: 480, handsOn: 6, step: "Deactivate the user in the care record",
    handover: { what: "Sign 3 open visit notes", by: "leaver", minutes: 20,
      ifMissed: "3 visit notes stay unsigned. The clinical supervisor has to close them with a late entry." } }),
  way({ id: "google", name: "Google Workspace", kind: "app", records: 320, signIn: "sso", removal: "creates",
    sessionMinutes: 14 * DAY, handsOn: 4, tool: "google", step: "Suspend the user and sign out every session",
    later: "Move the Drive files before the user is deleted. Deleted users can only be restored for 20 days." }),
  way({ id: "slack", name: "Slack", kind: "app", records: 40, signIn: "sso", removal: "removes", removalMinutes: 40,
    handsOn: 2, onChecklist: true, step: "Deactivate the member" }),
  way({ id: "phone", name: "Call and text line", kind: "app", records: 210, signIn: "password", handsOn: 5,
    step: "Deactivate the phone user",
    handover: { what: "Point the number at the covering navigator", by: "it", minutes: 10,
      ifMissed: "Members who call or text this number reach nobody." } }),
  way({ id: "rides", name: "Ride booking portal", kind: "app", records: 260, signIn: "password", sessionMinutes: 720,
    handsOn: 12, step: "Have the vendor's support line remove the user" }),
  way({ id: "eligibility", name: "Eligibility portal (shared login)", kind: "shared", records: 5200, handsOn: 10,
    step: "Change the shared password and tell the 4 people who use it" }),
  way({ id: "reminders", name: "Visit reminder export key", kind: "token", records: 1900, handsOn: 4,
    step: "Delete the key in the care record's integration page",
    handover: { what: "Run the reminder export under a service account", by: "it", minutes: 15,
      ifMissed: "Visit reminders to members stop." } }),
  way({ id: "forward", name: "Mail forwarding to a private address", kind: "forward", records: 140, handsOn: 2,
    tool: "exchange", step: "Remove the forwarding address and forwarding rules" }),
  way({ id: "laptop", name: "Laptop with offline files", kind: "device", records: 85, handsOn: 3, onlineIn: 0,
    tool: "intune", onChecklist: true, step: "Send the wipe",
    later: "Keep the device record until the wipe has reported back. If it is deleted first, the wipe can be lost." }),
];

const ANALYST: Way[] = [
  way({ id: "entra", name: "Microsoft Entra account", kind: "identity", handsOn: 3, tool: "entra", onChecklist: true,
    step: "Block sign-in and revoke sessions" }),
  way({ id: "m365", name: "Microsoft 365 mail and files", kind: "app", records: 60, signIn: "sso", sessionMinutes: 15 }),
  way({ id: "google", name: "Google Workspace", kind: "app", records: 2600, signIn: "sso", removal: "creates",
    sessionMinutes: 14 * DAY, handsOn: 4, tool: "google", onChecklist: true,
    step: "Suspend the user and sign out every session",
    later: "Move the Drive files before the user is deleted. Deleted users can only be restored for 20 days." }),
  way({ id: "reporting", name: "Reporting database login", kind: "app", records: 8400, signIn: "password", handsOn: 5,
    step: "Disable the database login and end its connections" }),
  way({ id: "load", name: "Nightly member load key", kind: "token", records: 8400, handsOn: 4,
    step: "Delete the key",
    handover: { what: "Run the nightly load under a service account", by: "it", minutes: 20,
      ifMissed: "Tonight's member list does not load. Tomorrow's outreach uses old data." } }),
  way({ id: "transfer", name: "Health plan file transfer (shared login)", kind: "shared", records: 8400, handsOn: 15,
    step: "Have the health plan change the password" }),
  way({ id: "slack", name: "Slack", kind: "app", records: 40, signIn: "sso", removal: "removes", removalMinutes: 40,
    handsOn: 2, step: "Deactivate the member" }),
  way({ id: "laptop", name: "Laptop with offline files", kind: "device", records: 2600, handsOn: 3, onlineIn: null,
    tool: "intune", step: "Send the wipe",
    later: "Keep the device record until the wipe has reported back. If it is deleted first, the wipe can be lost." }),
];

export interface Sample { id: string; label: string; notice: number; ways: Way[] }

export const SAMPLES: Sample[] = [
  { id: "navigator", label: "Care navigator, gave notice", notice: 2 * DAY, ways: NAVIGATOR },
  { id: "analyst", label: "Contract data analyst, let go today", notice: 0, ways: ANALYST },
];
