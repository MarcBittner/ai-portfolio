import type { Change } from "./api";

export type Group = "stuck" | "alone" | "ask" | "refused" | "done";

export function group(c: Change): Group {
  if (c.state === "unknown" || c.state === "conflict") return "stuck";
  if (c.state === "saved" || c.state === "undone" || c.state === "rejected" || c.state === "same") return "done";
  if (c.verdict === "refused") return "refused";
  return c.verdict === "alone" && c.state === "proposed" ? "alone" : "ask";
}

export const ready = (c: Change) => c.state === "approved" || c.state === "unknown" || group(c) === "alone";

const n = (k: number, one: string, many: string) => `${k} ${k === 1 ? one : many}`;

export function summary(changes: Change[]): string {
  const open = changes.filter((c) => !["done"].includes(group(c)));
  if (!changes.length) return "The agent found nothing to change in this call.";
  if (!open.length) return "Everything from this call is dealt with.";
  const of = (g: Group) => open.filter((c) => group(c) === g);
  const waiting = of("ask").filter((c) => c.state !== "approved").length;
  const approved = open.filter((c) => c.state === "approved").length;
  const parts = [
    of("stuck").length && `${n(of("stuck").length, "change is", "changes are")} stuck`,
    of("alone").length && `the agent may save ${of("alone").length} alone`,
    approved && `you approved ${approved}`,
    waiting && `${n(waiting, "waits", "wait")} for you`,
    of("refused").length && `${n(of("refused").length, "was", "were")} refused`,
  ].filter(Boolean) as string[];
  const s = parts.join(", ") + ".";
  return s[0].toUpperCase() + s.slice(1);
}

export function split(text: string, quote: string): [string, string, string] {
  const at = text.toLowerCase().indexOf(quote.trim().toLowerCase());
  return at < 0 ? [text, "", ""] : [text.slice(0, at), text.slice(at, at + quote.trim().length), text.slice(at + quote.trim().length)];
}
