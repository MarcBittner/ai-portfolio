import { addWeeks, milestoneName, type Choice, type Inputs, type System } from "./model";
import type { Plan, Row } from "./plan";

export const dollars = (v: number) => "$" + Math.round(v).toLocaleString("en-US");
export const short = (v: number) => {
  const r = Math.round(v);
  if (r >= 999_500) return `$${(r / 1e6).toFixed(2).replace(/\.?0+$/, "")}M`;
  return r >= 1000 ? `$${Math.round(r / 1000)}k` : `$${r}`;
};
export const percent = (p: number) => `${Math.round(p * 100)}%`;
export const weeks = (n: number) => `${n} week${n === 1 ? "" : "s"}`;
export const day = (monday: string, week: number) => date(addWeeks(monday, week));
export const date = (iso: string) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const CHOICE: Record<Choice, string> = {
  sign: "Sign before the result",
  exit: "Sign with an exit clause",
  wait: "Wait for the result",
};
export const decision = (r: Row, past = false) =>
  r.choice === "after" ? (past ? "No longer at risk" : "Do not sign yet") : r.choice === "regardless" ? "Needed either way" : CHOICE[r.choice];

export function whyDate(r: Row, s: System, monday: string): string {
  const due = `${day(monday, r.need)} (${s.lead ? weeks(s.lead) + " before" : "the week of"}: ${milestoneName(s.need)})`;
  if (r.why.kind === "seat") return `The validation lead has to finish this one before starting ${r.why.name}. That sets the date, not the deadline of ${due}.`;
  if (r.why.kind === "after") return `${r.why.name} is built on this system and needs it live by ${day(monday, r.live)}. The system's own deadline is ${due}.`;
  if (r.why.kind === "late") return `It has to be live by ${due}. The plan reaches that ${weeks(r.late)} late.${r.why.name ? ` The validation lead is busy with ${r.why.name} until ${day(monday, r.validate)}.` : r.choice === "wait" ? " It is signed only once the result is in." : ""}`;
  return `It has to be live by ${due}. The steps are counted back from there.`;
}

/** The sum behind the choice, with every number in it on the screen or in the list. */
export function whyChoice(r: Row, s: System, x: Inputs, past = false): string {
  const fail = percent(1 - x.chance);
  const bridge = s.stopgap ? `Meanwhile: ${s.stopgap}.` : "There is no stopgap for it.";
  const lateText = r.late > 0 ? ` It goes live ${weeks(r.late)} late. ${bridge}` : "";
  const early =
    r.why.kind === "seat" ? `It goes this early so that the validation lead is free for ${r.why.name}.` : r.why.kind === "after" ? `${r.why.name} is built on it.` : "";
  if (x.forced[s.name] && s.gated && r.choice !== "after") return `You chose this.${lateText}`;
  if (r.choice === "regardless") return `${early || "The company needs it even if the trial fails."}${lateText}`;
  if (r.choice === "after" && past) return `The company needs it now that the trial succeeded.${early && " " + early}${lateText}`;
  if (r.choice === "after" && r.late > 0) return `It is signed after the result, so no contract money is at risk.${lateText}`;
  if (r.choice === "after") return `Its last safe signing day comes after the result. Signing sooner only puts money at risk.${lateText}`;
  if (r.choice === "wait") return `Waiting is cheaper than risking the money.${lateText}`;
  if (r.choice === "exit")
    return `The clause costs ${short(s.exitFee!)}. Without it, a ${fail} chance of failure puts the ${short(s.license)} license at risk, which is ${short((1 - x.chance) * s.license)} on average.${early && " " + early}${lateText}`;
  if (s.exitFee === null) return `The vendor sells no exit clause, and waiting would cost more than the risk.${early && " " + early}${lateText}`;
  return `The clause costs ${short(s.exitFee)}. The license at risk is only ${short((1 - x.chance) * s.license)} on average.${early && " " + early}${lateText}`;
}

export interface Change { name: string; text: string }
export function changes(a: Plan, b: Plan, monday: string): Change[] {
  return b.rows.flatMap((r) => {
    const old = a.rows.find((o) => o.name === r.name);
    if (!old) return [];
    const parts: string[] = [];
    if (old.choice !== r.choice) parts.push(`${decision(old)} → ${decision(r)}`);
    if (old.sign !== r.sign) parts.push(`sign by ${day(monday, r.sign)}, ${weeks(Math.abs(r.sign - old.sign))} ${r.sign > old.sign ? "later" : "sooner"}`);
    if (old.late !== r.late) parts.push(r.late ? `live ${weeks(r.late)} late` : "no longer late");
    return parts.length ? [{ name: r.name, text: parts.join("; ") }] : [];
  });
}

export const hired = (saves: number, price: number) =>
  `The new validation lead saves ${short(Math.max(0, saves))} on average and costs ${short(price)}. ${saves > price ? "Worth it." : "Not worth it."}`;
export const seatVerdict = (saves: number, price: number) =>
  saves > price
    ? `Hire one. It saves ${short(saves)} on average and costs ${short(price)}.`
    : saves > 0.5
      ? `Not worth it. It saves ${short(saves)} on average and costs ${short(price)}.`
      : `Not worth it. It saves nothing in this plan and costs ${short(price)}.`;

export function note(x: Inputs, p: Plan, monday: string, seat: string | null): string {
  const list = (rows: Row[], f: (r: Row, s: System) => string) =>
    rows.length ? rows.sort((a, b) => a.sign - b.sign).map((r) => "- " + f(r, x.systems.find((s) => s.name === r.name)!)).join("\n") : "- None";
  const by = (...c: Row["choice"][]) => p.rows.filter((r) => c.includes(r.choice));
  const late = p.rows.filter((r) => r.late > 0);
  const past = p.readout === 0;
  return [
    `IT contracts and the trial result, plan of ${date(monday)}`,
    ...(past ? ["The trial result is in. This plan assumes that the trial succeeded."] : [
    `The trial result is due ${date(x.dates.readout)}. We assume a ${percent(x.chance)} chance of success.`,
    `If the trial fails, ${dollars(p.lossIfFail)} is lost on the contracts below.`,
    `\nSign before the result:`,
    list(by("sign", "exit"), (r) => `${r.name}: by ${day(monday, r.sign)}, ${r.choice === "exit" ? "with an exit clause" : "no exit clause"}. Lost if the trial fails: ${dollars(r.lossIfFail)}.`)]),
    past ? `\nNeeded because the trial succeeded:` : `\nNot before the result:`,
    list(by("after", "wait"), (r) => `${r.name}: sign by ${day(monday, r.sign)}.`),
    `\nNeeded whatever the result:`,
    list(by("regardless"), (r) => `${r.name}: sign by ${day(monday, r.sign)}, live ${day(monday, r.live)}.`),
    ...(late.length ? [`\nLate in this plan:`, list(late, (r, s) => `${r.name}: ${weeks(r.late)}. ${s.stopgap ? "Meanwhile: " + s.stopgap + "." : "No stopgap."}`)] : []),
    ...(seat ? [`\nValidation staff: ${seat}`] : []),
  ].join("\n");
}
