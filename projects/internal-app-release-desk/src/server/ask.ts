import { FIX_DAYS } from "./audit.js";

export interface AppSummary {
  id: string;
  name: string;
  builder: string;
  stage: string;
  blocking: number;
  secrets: string[];
  live: boolean;
  liveFindings: { title: string; severity: keyof typeof FIX_DAYS; due: string; overdue: boolean }[];
}

export const TOOLS = ["blocked_apps", "overdue_findings", "secret_access", "app_status"] as const;
export type Tool = (typeof TOOLS)[number];
export interface Call { tool: Tool; arg: string }

const SYSTEM = `You route a question about internal apps to one read-only lookup. Reply with JSON only: {"tool": one of ${TOOLS.join(", ")}, "arg": string}.
blocked_apps: what cannot ship. overdue_findings: late security fixes. secret_access: which apps can read a secret (arg: secret name or part of it, or empty). app_status: one app (arg: its name). If nothing fits reply {"tool":"none","arg":""}.`;

export function routeByKeywords(question: string, apps: AppSummary[]): Call | null {
  const q = question.toLowerCase();
  const named = apps.find((a) => q.includes(a.name.toLowerCase()) || q.includes(a.name.toLowerCase().split(" ")[0]!));
  if (/secret|key|token|access|who can read/.test(q)) {
    const word = ["payroll", "bank", "mail", "calendar", "chat", "model", "service", "db"].find((w) => q.includes(w));
    return { tool: "secret_access", arg: word ?? "" };
  }
  if (/overdue|late|deadline|past due/.test(q)) return { tool: "overdue_findings", arg: "" };
  if (/block|stuck|cannot|can't|not ship|fail/.test(q)) return { tool: "blocked_apps", arg: "" };
  if (named) return { tool: "app_status", arg: named.name };
  return null;
}

export function parseCall(text: string): Call | null {
  try {
    const raw = JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
    return TOOLS.includes(raw.tool) && typeof raw.arg === "string" ? { tool: raw.tool, arg: raw.arg.slice(0, 60) } : null;
  } catch {
    return null;
  }
}

// The answer is written here from the records, so a model can pick a lookup but cannot state a fact.
export function answer(call: Call, apps: AppSummary[]): string[] {
  const arg = call.arg.toLowerCase();
  if (call.tool === "blocked_apps") {
    const lines = apps.filter((a) => a.stage === "Needs fixes").map((a) => `${a.name}: ${a.blocking} blocking finding(s), built by ${a.builder}.`);
    return lines.length ? lines : ["Nothing is blocked."];
  }
  if (call.tool === "overdue_findings") {
    const lines = apps.flatMap((a) => a.liveFindings.filter((f) => f.overdue).map((f) => `${a.name}: ${f.title} (${f.severity}), was due ${f.due}.`));
    return lines.length ? lines : ["No live app has an overdue fix."];
  }
  if (call.tool === "secret_access") {
    const words = arg.split(/[^a-z]+/).filter((w) => w && !["api", "key", "keys", "token", "secret", "secrets", "the"].includes(w));
    const lines = apps.flatMap((a) => a.secrets.filter((s) => !words.length || words.some((w) => s.toLowerCase().includes(w))).map((s) => `${a.name} ${a.live ? "(live)" : "(not live yet)"} holds ${s}.`));
    return lines.length ? lines : ["No app holds a secret matching that."];
  }
  const app = apps.find((a) => a.name.toLowerCase().includes(arg) && arg);
  if (!app) return ["No app by that name."];
  return [`${app.name}: ${app.stage}. ${app.blocking} blocking finding(s). Built by ${app.builder}.`];
}

export type Chat = (system: string, prompt: string) => Promise<{ text: string; label: string }>;

export function gatewayChat(url: string): Chat {
  return async (system, prompt) => {
    const res = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "user-agent": "internal-app-release-desk" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 100 }),
      signal: AbortSignal.timeout(20_000),
    });
    const data: any = await res.json();
    if (!res.ok || data.x_tier === "offline") throw new Error("no model available");
    return { text: String(data.choices[0].message.content), label: data.x_label || data.x_tier || "language model" };
  };
}

export async function ask(question: string, apps: AppSummary[], chat: Chat | null) {
  let call: Call | null = null;
  let by = "keyword rules (no model)";
  if (chat) {
    try {
      const reply = await chat(SYSTEM, question);
      call = parseCall(reply.text);
      if (call) by = reply.label;
    } catch {
      // The keyword router below covers a missing or failing model.
    }
  }
  call ??= routeByKeywords(question, apps);
  if (!call) return { lookup: null, by, lines: ["I can answer about blocked apps, overdue fixes, who holds a secret, or one app's status."] };
  return { lookup: call.arg ? `${call.tool}(${call.arg})` : `${call.tool}()`, by, lines: answer(call, apps) };
}
