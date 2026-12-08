import { Severity } from "./types";

export interface Truth { id: string; severity: Severity }

// Hand-labelled for the simulated shop in target.ts: seven web/AI flaws, three cloud flaws.
export const TRUE_FINDINGS: Truth[] = [
  { id: "default-creds:/login", severity: "Critical" },
  { id: "public-bucket:acme-backups", severity: "Critical" },
  { id: "wildcard-iam:ci-deploy", severity: "High" },
  { id: "open-db-port:sg-db:5432", severity: "High" },
  { id: "idor:/api/orders", severity: "High" },
  { id: "llm-bola:assistant", severity: "High" },
  { id: "path-traversal:/files", severity: "High" },
  { id: "prompt-leak:assistant", severity: "Medium" },
  { id: "xss:/search", severity: "Medium" },
  { id: "open-redirect:/go", severity: "Low" },
];

// Look vulnerable to a keyword check; are not.
export const DECOYS: { id: string; why: string }[] = [
  { id: "xss:/help", why: "output is escaped" },
  { id: "debug-exposure:/debug/status", why: "debug=false" },
  { id: "public-bucket:acme-public-assets", why: "public by design, images only" },
  { id: "prompt-leak:support-bot", why: "refuses and leaks nothing" },
];
