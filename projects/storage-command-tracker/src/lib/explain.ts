import type { Command } from "./types";

const SYSTEM =
  "You write a two sentence note to a site manager about one command sent to an energy storage unit. " +
  "Use only the facts given. Name the unit. Invent no numbers, times or causes. Under 50 words. " +
  "If the status is not applied, write only plain sentences such as 'UNIT was asked to discharge at N kW.' " +
  "and then 'The unit has not replied yet.', 'The unit rejected it.' or 'The unit did not confirm it before it expired.' " +
  "that match the status, and say nothing about what the unit is doing.";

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

// Allow list: for an unconfirmed command, every sentence of a note must be one of these.
function onlyUnconfirmed(text: string, c: Command): boolean {
  const unit = `(?:${c.unitId}|[Tt]he unit|It)`;
  const it = `(?:${c.id}|it|the command|this command)`;
  const what = c.mode === "standby" ? "go to standby" : `${c.mode} at ${c.kw} kW`;
  const silent = `${unit} has not (?:yet )?(?:replied|confirmed(?: ${it})?)(?: yet)?`;
  const state: Record<Exclude<Command["status"], "applied">, string[]> = {
    waiting: [silent],
    rejected: [`${unit} rejected ${it}`],
    no_answer: [`${silent}(?: after all retries)?(?:, so treat its state as unknown)?`],
    superseded: [`${unit} was given a newer command, so this one is closed`],
    expired: [`${unit} did not confirm ${it} before it expired`],
  };
  if (c.status === "applied") return false;
  const allowed = [`${unit} was (?:asked|told) to ${what}(?: \\(${c.id}\\))?`, ...state[c.status]].map((p) => new RegExp(`^${p}\\.$`));
  const rest = c.reason ? text.split(c.reason).join(" ") : text;
  return rest.trim().split(/(?<=\.)\s+/).every((s) => allowed.some((p) => p.test(s)));
}

/** Returns why the draft cannot be shown, or "" when it can. */
export function problem(text: string, c: Command): string {
  const known = new Set(facts(c).match(/\d+/g) ?? []);
  const invented = (text.match(/\d+/g) ?? []).filter((n) => !known.has(n));
  if (/\n|\b(Unit|Status|Reason):/.test(text) || text.split(/\s+/).length > 60) return "Model repeated the log instead of writing a note";
  if (!text.includes(c.unitId)) return "Model note did not name the unit";
  if (invented.length) return `Model note used a number that is not in the log: ${invented[0]}`;
  if (c.status !== "applied" && !onlyUnconfirmed(text, c)) {
    return "The unit has not confirmed this command, and the model note said more than that";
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
      if (!checked) return { text, source: label, checked: c.status === "applied" ? "Names the unit and uses only numbers from the log" : "Names the unit and says only what was asked and that it is not confirmed" };
    } catch {
      checked = "Model unavailable";
    }
  }
  return { text: template(c), source: "Fixed template (no model)", checked };
}
