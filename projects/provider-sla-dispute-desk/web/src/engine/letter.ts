import type { ProviderReview } from "./review";
import type { Contract } from "./types";
import { dayName, duration, evidence, money, monthName, percent, ruleName, RULES } from "./words";

/** The text to send: a dispute, a correction, an acceptance or a note for the service review. */
export function letter(r: ProviderReview, contract: Contract): string {
  const cash = (n: number) => money(n, contract.currency);
  const month = monthName(contract.month);
  const { terms } = r;
  const standing = r.tickets.filter((t) => t.standing);
  const claims = standing.filter((t) => t.favour === "us");
  const corrections = standing.filter((t) => t.favour === "provider");
  const out: string[] = [];
  const subject = {
    dispute: `Notice of dispute: ${month} service level report`,
    "too-late": `For the service review: ${month} service levels`,
    correct: `Correction to your ${month} service level report`,
    accept: `Acceptance of the ${month} service level report`,
  }[r.decision];
  out.push(`To: ${terms.name}`, `Subject: ${subject}`, "");

  if (r.decision === "dispute")
    out.push(
      `We received your report on ${dayName(terms.reportReceived)}. We dispute it inside the ${terms.disputeDays} business days the contract allows, which end on ${dayName(r.deadline)}.`,
    );
  if (r.decision === "too-late")
    out.push(`The time to dispute your report ended on ${dayName(r.deadline)}, so this is not a claim for a credit. We want to discuss the tickets below in the next service review.`);
  if (r.decision === "correct")
    out.push(`Your report is stricter on you than the contract. Its figures give a credit of ${cash(r.offered)}. By our ticket history ${r.due > 0 ? `${cash(r.due)} is due` : "no credit is due"}.`);
  if (r.decision === "accept") out.push(`We accept your report. The credit for the month is ${cash(r.due)}.`);

  out.push("", "Service levels, resolved within target:");
  for (const l of r.levels) {
    if (!l.reported.total && !l.contract.total) continue;
    const side = (t: typeof l.reported) => (t.total ? `${t.met} of ${t.total} (${percent(t.percent)})` : "no tickets");
    const excused = l.contract.lowVolume && !l.contract.failed && l.contract.met < l.contract.total;
    out.push(`- ${l.level}: you report ${side(l.reported)}. Our history shows ${side(l.contract)}.${l.required ? ` Required: ${l.required} %.` : ""}${excused ? " This stays inside the low volume clause." : ""}`);
  }

  const block = (title: string, list: typeof standing) => {
    if (!list.length) return;
    out.push("", title);
    list.forEach((t, i) => {
      const theirs = t.reported ? `your report ${t.reported.level}, ${duration(t.reported.minutes)}, ${t.reported.met ? "met" : "missed"}` : "not in your report";
      const ours = t.claimed.counted
        ? `by the contract ${t.claimed.level}, ${duration(t.claimed.minutes)} against ${duration(t.claimed.target)}, ${t.claimed.met ? "met" : "missed"}`
        : "not to be counted in this month";
      out.push(`${i + 1}. ${t.number}: ${theirs}; ${ours}.`);
      for (const e of evidence(t, r, contract, true)) {
        const clause = terms.clauses[e.rule];
        const dropped = r.points.some((p) => p.rule === e.rule && p.dropped);
        if (!dropped) out.push(`   ${ruleName(e.rule, true)}${clause ? ` (${clause})` : ""}. ${e.text}`);
      }
    });
  };
  block(r.decision === "dispute" ? "Tickets we dispute:" : "Tickets with a different result:", claims);
  block("Corrections in your favour:", corrections);

  out.push("");
  if (r.decision === "dispute") {
    out.push("We ask you to:");
    let n = 1;
    if (r.gain > 0) out.push(`${n++}. Credit ${cash(r.due)} for ${month}${r.offered > 0 ? ` instead of the ${cash(r.offered)} your own figures give` : ""}.`);
    if (r.plan.length) out.push(`${n++}. Send an improvement plan for ${r.plan.join(" and ")}, which has reached the number of failed months in the contract.`);
    out.push(`${n}. Send a corrected report, with the start, pauses and end of the clock for each ticket above.`);
  } else if (r.decision === "correct") {
    out.push(`Please send a corrected report and ${r.due > 0 ? `a credit of ${cash(r.due)}` : "do not issue the credit"}.`);
  } else if (standing.length) {
    out.push("Please correct these tickets in your next report.");
  }
  return out.join("\n").trimEnd() + "\n";
}

const cell = (v: string | number) => {
  // A leading = + - @ would run as a formula when the file is opened in a spreadsheet.
  const s = /^[=+\-@\t]/.test(String(v)) ? `'${v}` : String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export function evidenceCsv(r: ProviderReview, contract: Contract): string {
  const rows: (string | number)[][] = [
    ["number", "title", "reported_priority", "reported_minutes", "reported_met", "contract_priority", "contract_minutes", "target_minutes", "contract_met", "in_favour_of", "given_up", "evidence"],
  ];
  for (const t of r.tickets)
    rows.push([
      t.number,
      t.title,
      t.reported?.level ?? "",
      t.reported?.minutes ?? "",
      t.reported ? (t.reported.met ? "yes" : "no") : "not in report",
      t.contract.counted ? t.contract.level : "",
      t.contract.counted ? t.contract.minutes : "",
      t.contract.counted ? t.contract.target : "",
      t.contract.counted ? (t.contract.met ? "yes" : "no") : "not counted",
      t.favour === "us" ? "customer" : "provider",
      t.standing ? "no" : "yes",
      evidence(t, r, contract).map((e) => `${RULES[e.rule].name}: ${e.text}`).join(" "),
    ]);
  return rows.map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}
