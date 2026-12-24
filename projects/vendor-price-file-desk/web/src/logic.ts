import type { Check, CostQuestion, Question, Row, State, Steps } from "./types";

const two = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const whole = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export const usd = (v: string | number | null): string => (v === null ? "" : two.format(Number(v)));
export const usd0 = (v: string | number | null): string => (v === null ? "" : whole.format(Number(v)));
export const count = (n: number, one: string, many = `${one}s`): string => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const percent = (ratio: string): string => {
  const p = (Number(ratio) - 1) * 100;
  return `${p > 0 ? "+" : ""}${p.toFixed(1)}%`;
};

const WORDS = ["No", "One", "Two", "Three"];

export function verdict(c: Check, vendor: string): { title: string; text: string; tone: "stop" | "go" | "done" } {
  const open = c.questions.filter((q) => q.open).length;
  const s = c.summary;
  const known = c.rows.length - s.missing - s.stop;
  if (open)
    return {
      tone: "stop",
      title: "Do not load this file yet",
      text: `The new price list from ${vendor} does not read the way last month's did. ${WORDS[open] ?? open} ${
        open === 1 ? "answer decides" : "answers decide"
      } what ${count(known, "SKU")} will do to your prices.`,
    };
  if (!s.writes)
    return { tone: "done", title: "Nothing to change", text: "Every price that can be loaded from this file is already in the store." };
  const asked = c.questions.some((q) => q.by === "you");
  return {
    tone: "go",
    title: `Ready to load ${count(s.writes, "change")}`,
    text: asked
      ? "Every question is answered. Rows that look wrong are held and keep today's price."
      : "No questions this time. The answers saved from the last file were tested on this one and still fit.",
  };
}

/** The line shown for a question that needs no more attention. */
export function answered(q: Question): string {
  if (q.id === "cost") return `Our cost is in the column ${q.answer}`;
  if (q.id === "carton")
    return Object.entries(q.answer)
      .map(([size, b]) => `Cartons of ${size}: the cost is for ${b === "carton" ? "the carton" : "one"}`)
      .join(". ");
  return q.answer === "stop" ? `Stop selling ${count(q.named, "SKU")} the email ends` : `Keep selling ${count(q.named, "SKU")} the email ends`;
}

export function costReason(q: CostQuestion): string {
  const best = q.columns.find((c) => c.name === q.recommended);
  if (!best) return "";
  const why = best.same
    ? `${count(best.same, "row")} in ${best.name} ${best.same === 1 ? "repeats" : "repeat"} last month's cost to the cent.`
    : `${best.name} sits closest to last month's costs (${percent(best.median)}).`;
  const rest = q.columns.filter((c) => c !== best && Number(c.median) >= 0.5 && Number(c.median) <= 2);
  return rest.length && best.same && rest.every((c) => !c.same) ? `${why} No row in ${rest.map((c) => c.name).join(" or ")} does.` : why;
}

export interface Step {
  label: string;
  value: string;
}
export function trace(s: Steps, typed: boolean): Step[] {
  const out: Step[] = [{ label: typed ? "Cost of one, typed by you" : s.carton > 1 ? "Cost of a carton in the file" : "Cost in the file", value: usd(s.file_cost) }];
  if (s.carton > 1) out.push({ label: `Divided by a carton of ${s.carton}`, value: usd(s.cost) });
  out.push({ label: `Plus freight ${usd(s.freight)}`, value: usd(s.landed) });
  out.push({ label: `Times markup ${s.markup}`, value: usd(s.marked) });
  const lifted = s.map !== null && Number(s.map) > Number(s.marked);
  if (s.map !== null) out.push({ label: lifted ? "MAP is higher, so MAP counts" : "MAP is lower, so it changes nothing", value: usd(s.map) });
  out.push({ label: "Up to the next dollar ending in 9", value: usd(s.list) });
  if (s.sale) {
    out.push({ label: `Sale, ${s.sale}% off`, value: usd(s.after_sale) });
    const held = s.map !== null && Number(s.map) > Number(s.after_sale);
    out.push({ label: held ? "MAP stops the sale, up to the next 9" : "Up to the next dollar ending in 9", value: usd(s.price) });
  }
  return out;
}

export type Filter = State | "all" | "repaired";
export const isRepaired = (r: Row): boolean =>
  r.line > 0 && r.state !== "new" && r.reason !== "sku_unclear" && r.file_sku.toUpperCase() !== r.sku.toUpperCase();
export function filterRows(rows: Row[], f: Filter, text: string): Row[] {
  const t = text.trim().toLowerCase();
  return rows.filter(
    (r) =>
      (f === "all" || (f === "repaired" ? isRepaired(r) : r.state === f)) &&
      (!t || `${r.sku} ${r.file_sku} ${r.name}`.toLowerCase().includes(t)),
  );
}
export const FIXABLE = new Set(["cost_move", "no_cost", "two_costs", "two_cartons", "no_carton"]);
export const WHY: Record<string, string> = {
  cost_move: "cost out of line", map_move: "MAP out of line", two_costs: "two costs", two_cartons: "two carton sizes", two_maps: "two MAPs",
  no_cost: "no cost", no_carton: "carton unclear", sku_unclear: "SKU unclear", thin_margin: "thin margin",
};
