import type { Edge, Found, Plan, TestFirst } from "./engine/plan";
import type { Fix, InputKey, Req, ReqKey, Rules, Vehicle } from "./engine/model";

export const REQ: Record<ReqKey, { name: string; short: string; unit: string; digits: number }> = {
  dv: { name: "Delta-v", short: "Delta-v", unit: "m/s", digits: 0 },
  gas: { name: "Time to turn water into gas", short: "Gas time", unit: "days", digits: 1 },
  heat: { name: "Electrolyser heat against radiator", short: "Heat", unit: "W", digits: 0 },
  wet: { name: "Launch mass", short: "Launch mass", unit: "kg", digits: 1 },
};
export const INPUT: Record<InputKey, { name: string; unit: string; digits: number }> = {
  isp: { name: "Isp from the hot-fires", unit: "s", digits: 1 },
  kwh: { name: "Electrolyser energy", unit: "kWh/kg", digits: 2 },
  dry: { name: "Dry mass with growth", unit: "kg", digits: 1 },
  leak: { name: "Leak", unit: "g a day", digits: 0 },
  power: { name: "Power to the electrolyser", unit: "W", digits: 0 },
  radiator: { name: "Radiator heat rejection", unit: "W", digits: 0 },
};

/** Cut, not rounded, so that a condition under the bar never reads as if it met it. */
export const pct = (c: number) => (c > 0.99 ? "over 99%" : c < 0.01 ? "under 1%" : `${Math.floor(c * 100 + 1e-9)}%`);
export const share = (c: number) => `${Math.round(c * 100)}%`;
export const nf = (x: number, d = 0) => x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
export const signed = (x: number, d = 0) => {
  const t = nf(Math.abs(x), d);
  return Number(t.replace(/,/g, "")) === 0 ? "0" : `${x < 0 ? "−" : "+"}${t}`;
};
export const dayNo = (n: number) => nf(n, Number.isInteger(n) ? 0 : 1);
export const days = (n: number) => `${dayNo(n)} ${n === 1 ? "day" : "days"}`;
export const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
export const names = (fixes: Fix[]) => (fixes.length ? list(fixes.map((f) => f.fix)) : "no fix");
export const failing = (reqs: Req[]) => reqs.filter((r) => !r.ok);
export const failWords = (reqs: Req[]) => list(failing(reqs).map((r) => `${REQ[r.key].short.toLowerCase()} (${pct(r.chance)})`));

/** The least chance that each condition holds at the same time. True however they are linked: the misses can at most add up. */
export const together = (reqs: Req[]) => Math.max(0, 1 - reqs.reduce((a, r) => a + 1 - r.chance, 0));
export const togetherText = (reqs: Req[]) => `All four at once: at least ${Math.floor(together(reqs) * 100 + 1e-9)}%.`;

export function verdict(p: Plan, rules: Rules): { good: boolean; text: string } {
  const what = p.ids.length ? "With these fixes the vehicle" : "As built, the vehicle";
  const f = failing(p.reqs);
  const late = p.finish - rules.shipDays;
  if (!f.length && late <= 0) return { good: true, text: `${what} closes, and it is ready on day ${dayNo(p.finish)} of ${dayNo(rules.shipDays)}.` };
  if (!f.length) return { good: false, text: `${what} closes, but ${days(late)} after the ship date.` };
  const miss = `${what} does not close: ${list(f.map((r) => REQ[r.key].short.toLowerCase()))} ${f.length > 1 ? "are" : "is"} under the ${rules.bar}% bar`;
  return { good: false, text: late > 0 ? `${miss}, and it is ${days(late)} late.` : `${miss}.` };
}

export function foundText(f: Found, plans: Plan[], rules: Rules): string {
  const closing = plans.filter((p) => p.closes);
  const inTime = closing.filter((p) => p.inTime).length;
  const count = `${plans.length} ${plans.length === 1 ? "combination" : "combinations"} checked, ${closing.length} close, ${inTime} of those by the ship date.`;
  if (f.kind === "ships") return `Soonest set that closes: ${names(f.plan.fixes)}. ${count}`;
  if (f.kind === "late") return `No set closes by day ${dayNo(rules.shipDays)}. The soonest one that closes is ready on day ${dayNo(f.plan.finish)}: ${names(f.plan.fixes)}. Move the date, or lower a requirement. ${count}`;
  return `No set of these fixes closes the vehicle. The nearest, with the fewest limits missed, is shown: ${names(f.plan.fixes)}. It needs a new idea or a lower requirement. ${count}`;
}

export function testText(t: TestFirst, full: Plan): string {
  return `${share(t.odds.small)}: the vehicle closes with ${names(t.small.fixes)}, ready on day ${dayNo(t.test.days + t.small.finish)}. ` +
    `${share(t.odds.full)}: you still need ${names(full.fixes)}, ready on day ${dayNo(t.latest)}. ` +
    `${share(t.odds.neither)}: neither set closes, and you know it before metal is cut.`;
}

export function note(v: Vehicle, p: Plan, tests: TestFirst[], edges: Edge[]): string {
  const r = v.rules;
  const out = [
    verdict(p, r).text, "", `Fixes: ${names(p.fixes)}.`, `Left out: ${names(v.fixes.filter((_, i) => !p.ids.includes(i)))}.`, "",
    ...p.reqs.map((q) => `- ${REQ[q.key].name}: ${nf(q.value, REQ[q.key].digits)} against ${nf(q.need, REQ[q.key].digits)} ${REQ[q.key].unit}, chance ${pct(q.chance)}${q.ok ? "" : ", under the bar"}`),
    ...(p.closes ? ["", togetherText(p.reqs)] : []),
  ];
  if (tests[0]) out.push("", `First: ${tests[0].test.test} (${days(tests[0].test.days)}). ${testText(tests[0], p)}`);
  if (p.closes) out.push("", "Look again if:", ...edges.flatMap((e) => edgeLines(e).map((l) => `- ${l}`)));
  const left = [...v.runs, ...v.cells].filter((x) => !x.counted);
  if (left.length) out.push("", `Runs left out: ${left.map((x) => (x.note ? `${x.run} (${x.note})` : x.run)).join("; ")}.`);
  return out.join("\n");
}

export function edgeLines(e: Edge): string[] {
  const i = INPUT[e.input];
  const line = (word: string, x: number, k: ReqKey) => `${i.name} goes ${word} ${nf(x, i.digits)} ${i.unit} (now ${nf(e.now, i.digits)}): ${REQ[k].short.toLowerCase()} fails`;
  return [...(e.low !== undefined ? [line("below", e.low, e.lowBreaks!)] : []), ...(e.high !== undefined ? [line("above", e.high, e.highBreaks!)] : [])];
}
