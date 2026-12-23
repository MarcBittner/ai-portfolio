import type { Command } from "./types";

const SYSTEM =
  "You write a two sentence note to a site manager about one command sent to an energy storage unit. " +
  "Use only the facts given. Name the unit. Do not say it is running unless the status is applied. " +
  "Invent no numbers, times or causes. Under 50 words.";

export function facts(c: Command): string {
  return [
    `Unit: ${c.unitId}`,
    `Command: ${c.id}, ${c.mode}${c.mode === "standby" ? "" : ` ${c.kw} kW`}`,
    `Status: ${c.status.replace("_", " ")}`,
    `Attempts: ${c.attempts}`,
    c.reason && `Reason: ${c.reason}`,
    ...c.log.map((l) => l.text),
  ].filter(Boolean).join("\n");
}

/** Returns why the draft cannot be shown, or "" when it can. */
export function problem(text: string, c: Command): string {
  const known = new Set(facts(c).match(/\d+/g) ?? []);
  const invented = (text.match(/\d+/g) ?? []).filter((n) => !known.has(n));
  if (/\n|\b(Unit|Status|Reason):/.test(text) || text.split(/\s+/).length > 60) return "Model repeated the log instead of writing a note";
  if (!text.includes(c.unitId)) return "Model note did not name the unit";
  if (invented.length) return `Model note used a number that is not in the log: ${invented[0]}`;
  if (c.status !== "applied" && /\b(is (now )?(running|discharging|charging)|succeeded|was applied|completed)\b/i.test(text)) {
    return "Model note claimed success for a command the unit has not confirmed";
  }
  return "";
}

export function template(c: Command): string {
  const what = c.mode === "standby" ? "go to standby" : `${c.mode} at ${c.kw} kW`;
  const state: Record<Command["status"], string> = {
    waiting: "has not replied yet",
    applied: "confirmed it",
    rejected: `rejected it. ${c.reason}`,
    no_answer: "has not replied after all retries, so treat its state as unknown",
    superseded: "was given a newer command, so this one is closed",
    expired: "did not confirm it before it expired",
  };
  return `${c.unitId} was asked to ${what} (${c.id}). The unit ${state[c.status]}.`;
}

export type Chat = (system: string, prompt: string) => Promise<{ text: string; label: string }>;

export function gateway(url: string, visitor: string): Chat {
  return async (system, prompt) => {
    const res = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "storage-command-tracker" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 160 }),
      signal: AbortSignal.timeout(30_000),
    });
    if (!res.ok) throw new Error(`model gateway ${res.status}`);
    const data = await res.json();
    if (data.x_tier === "offline") throw new Error("no model available");
    return { text: String(data.choices[0].message.content).trim(), label: data.x_label || data.x_tier || "language model" };
  };
}

export async function explain(c: Command, chat: Chat | null) {
  let checked = "Model unavailable";
  if (chat) {
    try {
      const { text, label } = await chat(SYSTEM, facts(c));
      checked = problem(text, c);
      if (!checked) return { text, source: label, checked: "Names the unit, uses only numbers from the log, claims no unconfirmed success" };
    } catch {
      checked = "Model unavailable";
    }
  }
  return { text: template(c), source: "Fixed template (no model)", checked };
}
