import type { Case, Check, NextCheck } from "./api";

export const STATUS = { verified: "Proven, may be paid", hold: "Hold", refused: "Stop, do not pay" } as const;

export const money = (n: number) => `$${n.toLocaleString("en-US")}`;

export function answer(c: Check): string {
  const who = c.speaker ? `${c.speaker}: ` : "";
  return who + ({
    confirmed: "yes", denied: "no", "no answer": "no answer", full: c.kind === "name" ? "same name" : "yes",
    close: "similar name", different: "different name", timeout: "timed out",
  }[c.result] ?? c.result);
}

export const KIND: Record<string, string> = {
  confirmation: "Asked a signer", name: "Asked whose account it is", letter: "Bank letter", deposit: "Test deposit",
};

export function action(o: NextCheck, checks: Check[]): string {
  const again = checks.some((c) => c.kind === o.kind && c.channel === o.label);
  if (o.kind === "name") return `${again ? "Ask again" : "Ask"}: ${o.label}`;
  return `Contact again`.slice(0, again ? undefined : 7) + `: ${o.label}`;
}

/** The sentence at the top: how many answers look good, and how few channels stand behind them. */
export function headline(c: Case): string {
  const good = c.checks.filter((x) => ["confirmed", "full"].includes(x.result)).length;
  if (c.status === "refused") return "The payee's own signer says this change is not theirs.";
  if (c.status === "verified") return "A thief would need to hold two channels to fake this.";
  if (c.takeovers?.length === 1) return `${good} good ${good === 1 ? "answer" : "answers"} on file, but one stolen channel is enough to undo the proof.`;
  return "This is not proven yet.";
}

export function source(set_by: string | null, days: number, recent: boolean, limit: number): string {
  if (!set_by) return "on file on its own";
  const when = `${days} ${days === 1 ? "day" : "days"} ago`;
  return recent ? `changed ${when} through: ${set_by}` : `changed ${when}, longer than ${limit} days, so it stands on its own`;
}
