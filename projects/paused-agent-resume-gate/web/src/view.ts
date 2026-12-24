import type { Action, Run, Verdict } from "./types";

export const LABEL: Record<Verdict, string> = {
  done: "Done", closed: "Closed", send: "Safe to send", resend_same_key: "Resend, same key",
  look_up: "Ask the tool first", adopt: "Landed, save receipt", withdraw: "Withdraw", wait: "Too early to tell",
  blocked: "Waits for its credit", ask_person: "Outcome unknown", reapprove: "Needs approval",
};

export const money = (c: number) =>
  (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const readable = (reason: string) =>
  reason.replace(/amount_cents: (\d+) to (\d+)/, (_, a, b) => `${money(Number(a))} to ${money(Number(b))}`);

const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
export const day = (iso: string) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
export const clock = (iso: string) => `${day(iso)} ${iso.slice(11, 16)}`;

export function cents(text: string): number | null {
  const clean = text.replace(/[$,\s]/g, "");
  return /^\d+(\.\d{1,2})?$/.test(clean) ? Math.round(Number(clean) * 100) : null;
}

export const memberIds = (text: string) =>
  [...new Set(text.toUpperCase().split(/[\s,;]+/).filter(Boolean))];

export type Group = { key: string; title: string; items: Action[] };

export function grouped(actions: Action[]): Group[] {
  const waiting = (a: Action) => a.verdict === "blocked" || a.verdict === "wait";
  const over = (a: Action) => a.verdict === "done" || a.verdict === "closed";
  return [
    { key: "person", title: "Needs a person", items: actions.filter((a) => a.needs_person) },
    { key: "worker", title: "The worker can settle these alone",
      items: actions.filter((a) => !a.needs_person && !waiting(a) && !over(a)) },
    { key: "waiting", title: "Waiting for something else", items: actions.filter(waiting) },
    { key: "over", title: "Done or closed", items: actions.filter(over) },
  ].filter((g) => g.items.length);
}

const n = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

export function headline(run: Run): { title: string; text: string; tone: "good" | "bad" | "open" } {
  const g = Object.fromEntries(grouped(run.actions).map((x) => [x.key, x.items.length]));
  const split = `${n(g.worker ?? 0, "action")} can go on without you. ${n(g.person ?? 0, "action")} `
    + `need${g.person === 1 ? "s" : ""} a person.${g.waiting ? ` ${g.waiting} wait for one of those.` : ""}`;
  const inFlight = run.actions.filter((a) => a.attempt_at && !a.receipt && a.verdict !== "closed").length;
  switch (run.status) {
    case "interrupted":
      return { title: `The worker died with ${n(inFlight, "call")} in flight`, tone: "bad",
        text: `No receipt was saved, so nobody knows which of them landed. ${split}` };
    case "waiting for approval":
      return { title: "Planned, and nothing has been sent", tone: "open",
        text: "Read the credits, then approve them. An approval covers exactly the call shown." };
    case "ready to work": return { title: "Ready to go on", tone: "open", text: split };
    case "needs a person":
      return { title: `${n(g.person ?? 0, "action")} left for you to decide`, tone: "open",
        text: "Everything the worker could settle alone is settled." };
    case "waiting":
      return { title: "Too early to tell", tone: "open",
        text: "A call may still be on its way. Move the clock 10 minutes, then resume." };
    case "running": return { title: "A worker holds this run", tone: "open", text: "Refresh in a moment." };
    default:
      return run.audit.wrong.length
        ? { title: "Finished, but the called systems disagree", tone: "bad",
          text: run.audit.wrong.map((w) => `${w.member}: paid ${w.payments.map(money).join(" + ") || "nothing"}, `
            + `should be ${money(w.should_cents)}`).join(". ") + "." }
        : { title: `Finished. ${n(run.audit.paid, "member")} credited once each, ${money(run.audit.total_cents)}`,
          tone: "good", text: "Checked against what the billing system and the till really hold." };
  }
}
