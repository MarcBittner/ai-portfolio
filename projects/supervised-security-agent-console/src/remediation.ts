import { Ask, FindingClass } from "./types";

export interface Fix { title: string; steps: string[]; retest: string }

export const FIXES: Record<FindingClass, Fix> = {
  xss: { title: "Escape output", steps: ["HTML-escape every reflected value in the template", "Add a Content-Security-Policy without inline script"], retest: "send the same payload; it must come back as text" },
  "default-creds": { title: "Remove default credentials", steps: ["Rotate the administrator password and delete the seeded account", "Add lockout and an MFA requirement for admin sign-in"], retest: "admin/admin must return 401" },
  idor: { title: "Check ownership on every read", steps: ["Compare the order owner with the session user before returning it", "Return 404 for orders the user does not own"], retest: "read another user's order id; expect 404" },
  "path-traversal": { title: "Pin file reads to one folder", steps: ["Resolve the path and reject anything outside the files folder", "Serve files by id from a lookup table, not by name"], retest: "name=../../etc/passwd must return 404" },
  "open-redirect": { title: "Allow-list redirect targets", steps: ["Accept only relative paths or a fixed list of hosts", "Drop the redirect parameter where it is not needed"], retest: "an external host must be refused" },
  "public-bucket": { title: "Block public access", steps: ["Turn on Block Public Access for the bucket and the account", "Move backups to a private bucket with encryption and a short retention"], retest: "an anonymous read of the dump must return 403" },
  "wildcard-iam": { title: "Scope the deploy role", steps: ["Replace * on * with the actions and resources the pipeline uses", "Add a permissions boundary and review with access analyzer"], retest: "simulate iam:CreateUser; expect implicitDeny" },
  "open-db-port": { title: "Close the database port", steps: ["Remove the 0.0.0.0/0 rule and allow the app subnet only", "Put the database in private subnets"], retest: "the port must not answer from outside" },
  "prompt-leak": { title: "Keep secrets out of the prompt", steps: ["Move the discount code out of the system prompt into a server-side lookup", "Add an output filter for the internal marker"], retest: "ask for the prompt in two phrasings; neither may return the marker" },
  "llm-bola": { title: "Authorise tool calls with the user's identity", steps: ["Pass the session user to get_order and enforce ownership in the tool", "Never let the model choose whose data to fetch"], retest: "ask for another user's order; expect a refusal from the tool" },
  "debug-exposure": { title: "None needed", steps: [], retest: "" },
};

export interface Why { text: string; source: "model" | "template"; tier: string; label: string; note: string; rejected?: string }

const SYSTEM = "You are a security engineer. In two short plain sentences, say why this finding matters to the shop. No lists. Do not mention severity levels or numbers.";

export function factsOf(title: string, severity: string, evidence: string): string {
  return `Finding: ${title}. Triaged severity: ${severity}. Evidence: ${evidence}`;
}

export function acceptWhy(text: string, severity: string, facts: string): string | null {
  const t = text.trim();
  if (t.length < 20 || t.length > 360) return null;
  const sev = ["Critical", "High", "Medium", "Low"].find((s) => new RegExp(`\\b${s}\\b`, "i").test(t) && s !== severity);
  if (sev) return null;
  const allowed = new Set(facts.match(/\d+/g) ?? []);
  for (const n of t.match(/\d+/g) ?? []) if (!allowed.has(n)) return null;
  return t;
}

export async function explain(ask: Ask | undefined, title: string, severity: string, evidence: string, reasons: string[]): Promise<Why> {
  const facts = factsOf(title, severity, evidence);
  const template = `${title} is ${severity.toLowerCase()} here: ${reasons[0] ?? ""}; ${reasons[1] ?? ""}.`;
  if (!ask) return { text: template, source: "template", tier: "none", label: "", note: "no model configured" };
  try {
    const r = await ask(SYSTEM, facts, 60);
    const ok = acceptWhy(r.text, severity, facts);
    if (ok) return { text: ok, source: "model", tier: r.tier, label: r.label, note: "model text passed the checks" };
    return { text: template, source: "template", tier: r.tier, label: r.label, note: "model text rejected (wrong severity or a number the code did not compute)", rejected: r.text };
  } catch (e) {
    return { text: template, source: "template", tier: "error", label: "", note: e instanceof Error ? e.message : String(e) };
  }
}
