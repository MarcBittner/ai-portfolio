import { CLIENT, CLIENT_CONTACT, FIRM, ITEMS, type Upload } from "./engagement";
import { check, isBlocked, matchByRules, type Match } from "./match";
import { MATCH_SYSTEM, NOTE_SYSTEM, matchPrompt, type Chat } from "./model";

export interface Suggestion { match: Match; model: { used: boolean; label?: string; rejected?: string } }

/** Second opinion for a file the rules could not place. */
export async function suggest(upload: Upload, chat: Chat, visitor: string): Promise<Suggestion> {
  const rules = matchByRules(upload);
  if (isBlocked(upload)) return { match: rules, model: { used: false, rejected: "Blocked files are never sent to the model." } };
  let reply;
  try {
    reply = await chat(MATCH_SYSTEM, matchPrompt(upload), visitor, 80);
  } catch (e) {
    return { match: rules, model: { used: false, rejected: (e as Error).message } };
  }
  const refuse = (why: string) => ({ match: rules, model: { used: false, label: reply.label, rejected: why } });
  const [rawId = "", ...rest] = reply.text.trim().split("\n")[0].split("|");
  const id = rawId.trim().toLowerCase();
  const quote = rest.join("|").trim().replace(/^["']|["']$/g, "");
  if (id === "none") return refuse("The model found no matching request.");
  const item = ITEMS.find((i) => i.id === id);
  if (!item) return refuse(`The model answered "${reply.text.trim().slice(0, 60)}", which is not a request on the list.`);
  if (quote.length < 8 || !upload.text.toLowerCase().includes(quote.toLowerCase())) return refuse(`The model picked "${item.title}" but its quote is not in the file.`);
  return { match: check(upload, item, quote, "model"), model: { used: true, label: reply.label } };
}

export interface Outstanding { id: string; note: string }
export interface Reminder { subject: string; body: string; model: { used: boolean; label?: string; rejected?: string } }

const OPENING = "We're making good progress on your year-end review. When you have a moment, could you send us the items below?";

export function openingProblem(text: string): string | null {
  if (text.length < 20 || text.length > 320) return "wrong length";
  if (/\d/.test(text)) return "it adds a number or date";
  if (/\[|\]|\{|\}|^\s*(dear|hi|hello|subject)\b/i.test(text)) return "it adds a greeting or a placeholder";
  if (/\b(fee|penalt|charge|legal action|deadline will|terminate)/i.test(text)) return "it adds a threat or a fee";
  return null;
}

export async function reminder(outstanding: Outstanding[], live: boolean, chat: Chat, visitor: string): Promise<Reminder> {
  const asks = ITEMS.flatMap((i) => {
    const o = outstanding.find((x) => x.id === i.id);
    return o ? [{ item: i, note: o.note }] : [];
  });
  let opening = OPENING;
  let model: Reminder["model"] = { used: false };
  if (live && asks.length) {
    try {
      const reply = await chat(NOTE_SYSTEM, `Documents still needed: ${asks.map((a) => a.item.title.replace(/,.*$/, "")).join("; ")}.`, visitor, 90);
      const text = reply.text.trim().replace(/\s+/g, " ").replace(/^["']|["']$/g, "");
      const problem = openingProblem(text);
      if (problem) model = { used: false, label: reply.label, rejected: `Model opening refused: ${problem}.` };
      else [opening, model] = [text, { used: true, label: reply.label }];
    } catch (e) {
      model = { used: false, rejected: (e as Error).message };
    }
  }
  const list = asks.map((a) => `- ${a.item.title} (due ${a.item.due}): ${a.note}`).join("\n");
  const body = asks.length
    ? `Hi ${CLIENT_CONTACT},\n\n${opening}\n\n${list}\n\nThank you,\n${FIRM}`
    : `Hi ${CLIENT_CONTACT},\n\nWe have everything we asked for. Thank you.\n\n${FIRM}`;
  return { subject: asks.length ? `${CLIENT}: ${asks.length} item${asks.length > 1 ? "s" : ""} still open` : `${CLIENT}: all items received`, body, model };
}
