import { FIELDS, USES, type Ask } from "./rules";

/** The answer to the client, in words they can check against their own request. */
export function replyToClient(asks: Ask[]): string {
  if (!asks.length) return "Nothing to answer yet. The wish list is empty.";
  const line = (a: Ask) => {
    const what = `- ${FIELDS[a.field].label} (${USES[a.use].toLowerCase()}): `;
    if (a.use === "unknown") return what + "please tell us what you want to do with it. That decides how it can travel.";
    if (a.use === "report") return what + "we cannot send this per patient. Let us agree on totals.";
    if (a.use === "market") return what + "we cannot send this. A permission for care in the app does not cover offers.";
    if (a.road === "card") return what + "our care card shows it inside your screen. Your server does not receive it.";
    if (a.road === "instruction") return what + "you get the field program.action, with what to do, for patients who allow it.";
    if (a.road === "nudge") return what + "you get nudge: true for patients who allow it. Use a neutral text such as \"You have an update\".";
    if (a.road === "send" && !FIELDS[a.field].free) return what + `you get the field ${a.field} for patients who allow it.`;
    if (a.road === "post") return what + "still open on our side.";
    return what + "we will not send this.";
  };
  return [
    "Hello,",
    "",
    "Here is how each item on your list will work:",
    ...asks.map(line),
    "",
    "Three things we need from your server:",
    "- Each message carries everything you may hold for that patient. Replace what you have with it.",
    "- Keep the highest message number per patient and ignore lower ones. A late request must not bring back what a patient has withdrawn.",
    "- When data is empty, delete what you hold.",
  ].join("\n");
}
