import type { Account } from "./data";
import { attainment, money, monthly, nextActions, openBlocker } from "./rules";

const SYSTEM = "You write the opening of an executive business review for a CTO, from the facts given. " +
  "Three or four plain sentences. Use the account name. Use only numbers that appear in the facts, written the same way. " +
  "Do not count, add up or compare anything, and write no number that is not in the facts. Promise nothing and invent nothing.";

export function facts(a: Account, cleared: string[] = []): string[] {
  const live = a.workloads.filter((w) => w.stage === "In production").map((w) => w.name);
  const blocked = a.workloads.filter((w) => openBlocker(w, cleared));
  return [
    `Account: ${a.name}`,
    `Current yearly run rate: ${money(monthly(a) * 12)}`,
    `Use against commit pace: ${Math.round(attainment(a) * 100)}%`,
    `In production: ${live.join(", ") || "none yet"}`,
    `Waiting on: ${blocked.map((w) => `${w.name} (${openBlocker(w, cleared)!.kind.toLowerCase()})`).join(", ") || "nothing"}`,
    `We propose next: ${nextActions(a, cleared)[0]?.text ?? "review the roadmap"}`,
  ];
}

export function problem(text: string, name: string, given: string[]): string {
  const figures = (s: string) => (s.match(/\$?\d[\d,.]*[KM%]?/g) ?? []).map((n) => n.replace(/[.,]$/, ""));
  const known = figures(given.join(" "));
  const invented = figures(text).filter((n) => !known.includes(n));
  if (invented.length) return `Model draft used a figure that is not in the facts: ${invented[0]}`;
  if (!text.includes(name)) return "Model draft did not name the account";
  if (/\b(guarantee|we promise|free of charge)\b/i.test(text)) return "Model draft made a promise";
  return "";
}

export function template(a: Account, cleared: string[] = []): string {
  const live = a.workloads.filter((w) => w.stage === "In production").map((w) => w.name.toLowerCase());
  const waiting = a.workloads.filter((w) => openBlocker(w, cleared))
    .map((w) => `${w.name.toLowerCase()} (${openBlocker(w, cleared)!.kind.toLowerCase()})`);
  return [
    `${a.name} runs at ${money(monthly(a) * 12)} a year on the platform, ${Math.round(attainment(a) * 100)}% of its commit pace.`,
    live.length ? `In production today: ${live.join(", ")}.` : "No workload is in production yet.",
    waiting.length ? `Waiting to move: ${waiting.join(", ")}.` : "No workload is blocked.",
    `What we propose next. ${nextActions(a, cleared)[0]?.text ?? "Review the roadmap together."}`,
  ].join(" ");
}

export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; label: string }>;

export const gateway: Chat = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no gateway");
  const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "major-account-adoption-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 250 }),
    signal: AbortSignal.timeout(30_000),
  });
  const data: any = await res.json();
  if (!res.ok || data.x_tier === "offline") throw new Error("no model available");
  return { text: String(data.choices[0].message.content).trim(), label: data.x_label || data.x_tier || "language model" };
};

export async function brief(a: Account, cleared: string[] = [], visitor = "", chat: Chat = gateway) {
  const given = facts(a, cleared);
  let reason = "Model unavailable";
  try {
    const { text, label } = await chat(SYSTEM, given.join("\n"), visitor);
    reason = problem(text, a.name, given);
    if (!reason) return { text, source: label, checked: "Every figure matches the account facts" };
  } catch {
    reason = "Model unavailable";
  }
  return { text: template(a, cleared), source: "Standard opening (no model)", checked: reason };
}
