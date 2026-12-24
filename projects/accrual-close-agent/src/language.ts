import type { Team } from "./data";
import { usd } from "./engine";
import type { Period, Policy, Proposal, VarianceRow } from "./types";
import { ACCOUNTS } from "./data";

export interface Reply { text: string; label: string }
export type Model = (system: string, prompt: string, visitor: string) => Promise<Reply | null>;

export const gatewayModel: Model = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return null;
  try {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 220, temperature: 0 }),
      signal: AbortSignal.timeout(12000),
    });
    if (!res.ok) return null;
    const d = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const text = d.choices?.[0]?.message?.content;
    if (!text || d.x_tier === "offline") return null;
    return { text, label: d.x_label ?? d.x_tier ?? "model" };
  } catch {
    return null;
  }
};

const RULES_LABEL = "built-in rules (no model answered)";

const amounts = (text: string) => [...text.matchAll(/\$?\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b)?/gi)].map((m) => Number(m[1].replace(/,/g, "")) * (m[2] ? 1000 : 1));

type Raw = { limit_dollars?: unknown; tolerance_percent?: unknown; always_ask_vendor?: unknown; spread_annual_bills?: unknown };

function byRules(team: Team, text: string): Raw {
  const t = text.toLowerCase();
  const raw: Raw = {};
  const pct = /(\d+(?:\.\d+)?)\s?(%|percent)/.exec(t);
  if (pct) raw.tolerance_percent = Number(pct[1]);
  const money = amounts(t.replace(/(\d+(?:\.\d+)?)\s?(%|percent)/g, "").replace(/\b12 months\b/g, ""))[0];
  if (money !== undefined) raw.limit_dollars = money;
  const vendor = team.vendors.find((v) => t.includes(v.name.toLowerCase()) || t.includes(v.name.split(" ")[0].toLowerCase()));
  if (vendor && /ask|check|review|show/.test(t)) raw.always_ask_vendor = vendor.name;
  if (/annual|yearly/.test(t)) raw.spread_annual_bills = !/expense|don't spread|do not spread|no prepaid/.test(t);
  return raw;
}

/** A model may only suggest; a value is kept when the sentence itself supports it. */
function check(team: Team, text: string, raw: Raw): Omit<Proposal, "by"> {
  const changes: Partial<Policy> = {};
  const summary: string[] = [];
  const said = amounts(text.replace(/(\d+(?:\.\d+)?)\s?(%|percent)/gi, ""));
  const percents = amounts(text);
  const lower = text.toLowerCase();
  const limit = Number(raw.limit_dollars);
  if (raw.limit_dollars != null && said.includes(limit) && limit >= 0 && limit <= 1_000_000) {
    changes.limitCents = Math.round(limit * 100);
    summary.push(`Posting limit becomes ${usd(changes.limitCents)}`);
  }
  const tol = Number(raw.tolerance_percent);
  if (raw.tolerance_percent != null && /%|percent/.test(lower) && percents.includes(tol) && tol >= 0 && tol <= 100) {
    changes.tolerancePct = tol;
    summary.push(`Monthly amounts may differ by up to ${tol}% and still count as steady`);
  }
  if (typeof raw.always_ask_vendor === "string") {
    const wanted = raw.always_ask_vendor.toLowerCase();
    const vendor = team.vendors.find((v) => v.name.toLowerCase() === wanted);
    if (vendor && lower.includes(vendor.name.split(" ")[0].toLowerCase())) {
      changes.alwaysAsk = [vendor.id];
      summary.push(`Always ask a person about ${vendor.name}`);
    }
  }
  if (typeof raw.spread_annual_bills === "boolean" && /annual|yearly/.test(lower)) {
    changes.annualAsPrepaid = raw.spread_annual_bills;
    summary.push(raw.spread_annual_bills ? "Spread annual bills over 12 months" : "Expense annual bills when billed");
  }
  return { changes, summary };
}

export async function propose(team: Team, text: string, model: Model, visitor: string): Promise<Proposal> {
  const reply = await model(
    "Turn a controller's instruction into JSON. Keys, all optional: limit_dollars (number), tolerance_percent (number), always_ask_vendor (one name from the list), spread_annual_bills (boolean). Include only what the instruction says. Reply with JSON only.",
    `Vendors: ${team.vendors.map((v) => v.name).join("; ")}\nInstruction: ${text}`,
    visitor,
  );
  const json = reply && /\{[\s\S]*\}/.exec(reply.text)?.[0];
  if (json) {
    try {
      const found = check(team, text, JSON.parse(json) as Raw);
      if (found.summary.length) return { ...found, by: reply.label };
    } catch {
      /* not JSON: the rules below read the sentence */
    }
  }
  return { ...check(team, text, byRules(team, text)), by: RULES_LABEL };
}

export function commentary(period: Period, rows: VarianceRow[]): string {
  const actual = rows.reduce((n, r) => n + r.actualCents, 0);
  const budget = rows.reduce((n, r) => n + r.budgetCents, 0);
  const off = rows.filter((r) => r.actualCents !== r.budgetCents).sort((a, b) => Math.abs(b.actualCents - b.budgetCents) - Math.abs(a.actualCents - a.budgetCents)).slice(0, 3);
  const gap = actual - budget;
  const head = `${period === "2026-11" ? "November" : "December"}: expenses of ${usd(actual)} against a budget of ${usd(budget)}, ${usd(Math.abs(gap))} ${gap >= 0 ? "over" : "under"}.`;
  const lines = off.map((r) => `${ACCOUNTS[r.account]} is ${usd(Math.abs(r.actualCents - r.budgetCents))} ${r.actualCents > r.budgetCents ? "over" : "under"}.`);
  return [head, ...lines].join(" ");
}
