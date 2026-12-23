import { createHash } from "node:crypto";
import { audit, secretsUsed, type Advisory, type Files, type Finding } from "./audit.js";

export interface Signoff { by: string; hash: string; at: string }

export interface App {
  id: string;
  name: string;
  builder: string;
  team: string;
  purpose: string;
  files: Files;
  fixes: Files;
  secretsGranted: string[];
  signoff: Signoff | null;
  live: { files: Files; hash: string; at: string; secrets: string[] } | null;
}

export type Stage = "Needs fixes" | "Waiting for sign-off" | "Signed off" | "Live";

export const REVIEWERS = ["Priya (Information Systems)", "Omar (Information Systems)"];

export class Refused extends Error {}

export function hashFiles(files: Files): string {
  const ordered = Object.keys(files).sort().map((k) => [k, files[k]]);
  return createHash("sha256").update(JSON.stringify(ordered)).digest("hex").slice(0, 12);
}

export function blockers(app: App, advisories: Advisory[]): Finding[] {
  return audit(app.files, advisories).filter((f) => f.blocking);
}

export function stage(app: App, advisories: Advisory[]): Stage {
  const hash = hashFiles(app.files);
  if (app.live?.hash === hash) return "Live";
  if (blockers(app, advisories).length) return "Needs fixes";
  return app.signoff?.hash === hash ? "Signed off" : "Waiting for sign-off";
}

export function signOff(app: App, reviewer: string, advisories: Advisory[], now: Date): App {
  if (reviewer === app.builder) throw new Refused("The person who built an app cannot sign off their own release.");
  if (!REVIEWERS.includes(reviewer)) throw new Refused("Only Information Systems can sign off a release.");
  const open = blockers(app, advisories).length;
  if (open) throw new Refused(`Sign-off refused: ${open} blocking finding${open === 1 ? "" : "s"} still open.`);
  if (app.live?.hash === hashFiles(app.files)) throw new Refused("This version is already live.");
  return { ...app, signoff: { by: reviewer, hash: hashFiles(app.files), at: now.toISOString() } };
}

export function deploy(app: App, advisories: Advisory[], now: Date): { app: App; removed: string[] } {
  const hash = hashFiles(app.files);
  if (app.live?.hash === hash) throw new Refused("This version is already live.");
  const open = blockers(app, advisories).length;
  if (open) throw new Refused(`Deploy refused: ${open} blocking finding${open === 1 ? "" : "s"} still open.`);
  if (!app.signoff) throw new Refused("Deploy refused: nobody has signed this off.");
  if (app.signoff.hash !== hash) throw new Refused("Deploy refused: the code changed after sign-off.");
  const used = secretsUsed(app.files);
  const secrets = app.secretsGranted.filter((s) => used.includes(s));
  const removed = app.secretsGranted.filter((s) => !used.includes(s));
  return { app: { ...app, secretsGranted: secrets, live: { files: app.files, hash, at: now.toISOString(), secrets } }, removed };
}
