import type { Lead, Tool } from "./types";

export const usd = (n: number) => `$${n.toLocaleString("en-US")}`;

export const byMoney = (tools: Tool[]) => {
  const drop = (t: Tool) => Number(t.verdict === "Cut" || t.verdict === "Consolidate");
  return [...tools].sort((a, b) => drop(b) - drop(a) || a.renews_in - b.renews_in);
};

export const worstFirst = (leads: Lead[], missedOnly: boolean) =>
  leads.filter((l) => !missedOnly || !l.met).sort((a, b) => a.tier - b.tier || b.hours - a.hours);
