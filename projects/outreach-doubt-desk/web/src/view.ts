import type { Message, Outcome, Play, Status, View } from "./types";

export const GROUPS: { status: Status; title: string }[] = [
  { status: "ask", title: "Needs your answer" },
  { status: "feed", title: "Waits for a late feed" },
  { status: "send", title: "May go" },
  { status: "rep", title: "Tell the rep instead" },
  { status: "no", title: "Stays back" },
  { status: "sent", title: "Sent" },
];
export const PLAY: Record<Play, string> = { renew: "renewal message", expand: "expansion message", intro: "first message" };
export const BUTTON = {
  sync: (feed: string) => `Sync ${feed.toLowerCase()} now`,
  use: (play: Play) => `Use the ${PLAY[play]} instead`,
  close: (ticket: string) => `Mark ${ticket} closed`,
};
export const title = (s: Status) => GROUPS.find((g) => g.status === s)!.title;

export function outcome(o: Outcome): string {
  return { send: "It may go.", rep: "A rep takes over.", no: "It stays back.", open: "", ask: "", feed: "", sent: "" }[o.status];
}

export function age(hours: number): string {
  const m = Math.max(0, Math.round(hours * 60));
  const h = Math.floor(m / 60);
  return h ? `${h} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`;
}

export function clock(iso: string): string {
  const d = new Date(`${iso.slice(0, 16)}:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-GB", {
    weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  });
}

export const inOrder = (v: View): Message[] => GROUPS.flatMap((g) => v.messages.filter((m) => m.status === g.status));

const many = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** The one thing worth doing now: a late feed first, because a sync costs nobody any thought. */
export function next(v: View): { text: string; message: string } | null {
  const late = v.feeds.find((f) => f.late && f.messages);
  if (late) {
    const m = v.messages.find((x) => x.question?.feed === late.name);
    return { text: `${late.label} is ${age(late.age_hours)} old. ${many(late.messages, "message")} would be wrong if it hides bad news.`, message: m?.id ?? "" };
  }
  const ask = inOrder(v).find((m) => m.status === "ask");
  if (ask) return { text: `${many(v.counts.ask, "message")} ${v.counts.ask === 1 ? "hangs" : "hang"} on a question only you can settle.`, message: ask.id };
  const go = inOrder(v).find((m) => m.status === "send");
  if (go) return { text: `No open question. ${many(v.counts.send, "message")} may go.`, message: go.id };
  return null;
}

export function doubts(v: View): string {
  const { found, matter } = v.doubts;
  if (!found) return "No doubtful matches between the systems.";
  const head = `${many(found, "doubtful match").replace("matchs", "matches")} between the systems.`;
  if (!matter) return `${head} None of them changes an answer, so you are not asked.`;
  const rest = found - matter;
  return `${head} ${matter} ${matter === 1 ? "changes" : "change"} an answer${rest ? `, the other ${rest} ${rest === 1 ? "does" : "do"} not and ${rest === 1 ? "is" : "are"} not asked` : ""}.`;
}
