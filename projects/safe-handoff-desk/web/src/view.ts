import type { Finding, View } from "./api";

export type Piece = { text: string; marked: boolean };

/** Splits a text into plain and marked pieces. Longer words win where two overlap. */
export function mark(text: string, words: string[]): Piece[] {
  const list = [...new Set(words.map((w) => w.trim()).filter(Boolean))].sort((a, b) => b.length - a.length);
  if (list.length === 0) return [{ text, marked: false }];
  const pattern = new RegExp(`(${list.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return text.split(pattern).map((t, i) => ({ text: t, marked: i % 2 === 1 })).filter((p) => p.text !== "");
}

export const wordsOf = (findings: Finding[], where: Finding["where"]) =>
  findings.filter((f) => f.where === where).flatMap((f) => f.words.split(", "));

export type Tone = "held" | "ask" | "goes" | "plain";
export type Verdict = { tone: Tone; title: string; detail: string };

const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

/** The request an address names. A broken address names none. */
export function idOf(hash: string): string {
  try {
    return decodeURIComponent(hash.slice(1));
  } catch {
    return "";
  }
}

/** Questions that hold the handoff back and that a yes would settle. */
/** More than two are ticked in the table instead. */
export const askButtons = (v: View) => (toAsk(v).length <= 2 ? toAsk(v) : []);
export const toAsk = (v: View) => (v.checked && !v.danger && !v.noFit && !v.send ? v.lines.filter((l) => l.ruling === "Ask" && l.required && !l.agreed && l.shown !== "Not said") : []);

/** The one sentence at the top: where this request stands. The buttons follow from the same state. */
export function verdict(v: View, side: "prototype" | "checked"): Verdict {
  const s = v.send;
  if (v.danger && v.checked)
    return v.takenAt
      ? { tone: "goes", title: "A person has this request.", detail: "The app sends nothing for it." }
      : { tone: "held", title: `Stop. ${v.name} may be in danger.`, detail: "No email, no text, no partner. A person has to take this now." };
  if (!v.checked || side === "prototype") {
    const n = v.prototype.findings.length;
    return n === 0
      ? { tone: "plain", title: "The word rules found nothing wrong in this draft.", detail: "That is not a proof. Run the checks to see exactly what would leave." }
      : { tone: "held", title: `${count(n, "thing")} in this draft must not leave.`, detail: `It carries over what ${v.name} never agreed to share, or says what nobody knows yet. Each fault is marked below.` };
  }
  if (s?.state === "Sending") return { tone: "ask", title: "Sending.", detail: `Waiting for ${s.partnerName}.` };
  if (s?.state === "Unknown")
    return s.same
      ? { tone: "ask", title: `Nobody knows yet if ${s.partnerName} has it.`, detail: `They gave no answer. ${v.name} has been told nothing. Ask the partner, or send again: the key ${s.key} keeps it to one copy.` }
      : { tone: "ask", title: `Nobody knows yet if ${s.partnerName} has it.`, detail: "What may be shared has changed since, so it cannot be sent again. Ask the partner first." };
  if (s?.state === "NotReceived" && s.same) return { tone: "ask", title: `${s.partnerName} does not have it.`, detail: "It was lost on the way. Send it again." };
  if (s?.state === "Delivered") {
    if (s.withdrawn.length > 0)
      return { tone: "ask", title: `${v.name} took a yes back, and ${s.partnerName} still has it.`, detail: `Still there: ${s.withdrawn.join(", ").toLowerCase()}.` };
    if (s.removed.length > 0) return { tone: "goes", title: `${s.partnerName} removed it.`, detail: `No longer there: ${s.removed.join(", ").toLowerCase()}. The note went too, because it could repeat it.` };
    return { tone: "goes", title: `${s.partnerName} has it.`, detail: s.textSent ? `Only now did the text go to ${v.name}.` : (s.textWhy ?? "") };
  }
  const why = s?.state === "Refused" ? s.problem + " " : "";
  if (v.blockers.length > 0) return { tone: "ask", title: v.noFit ? "This partner is the wrong one." : "Not ready to send.", detail: why + v.blockers.join(" ") + (toAsk(v).length > 2 ? " Tick each yes in the table below." : "") };
  if (s?.state === "Refused" && s.partnerName === v.partnerName)
    return { tone: "ask", title: `${s.partnerName} said no.`, detail: `${s.problem.replace(`${s.partnerName} said no: `, "")} ${v.name} has been told nothing. Pick another partner below, or approve it again.` };
  const unread = v.notRead.length > 0 ? `The rules could not read ${count(v.notRead.length, "sentence")} of the message. Read ${v.notRead.length === 1 ? "it" : "them"} yourself first. ` : "";
  const go = v.lines.filter((l) => l.ruling === "Goes").length;
  const stay = v.lines.filter((l) => l.ruling !== "Goes").length;
  return { tone: s?.state === "Refused" ? "ask" : "goes", title: `${count(go, "fact")} can go. ${stay === 0 ? "Nothing" : count(stay, "topic")} ${stay === 1 ? "stays" : "stay" + (stay === 0 ? "s" : "")} here.`, detail: why + unread + `Read the message for danger. Then read what ${v.partnerName} would get, and approve it.` };
}
