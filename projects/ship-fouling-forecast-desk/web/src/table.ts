import type { Dose, Port, Reading } from "./types";
import { DOSES } from "./types";

const rows = (text: string) => text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).map((l) => l.split(/[,;\t]/).map((c) => c.trim()));

function num(cell: string | undefined, what: string, line: number): number {
  const x = Number(cell);
  if (!cell || !Number.isFinite(x)) throw new Error(`Line ${line}: ${what} must be a number, not "${(cell ?? "").slice(0, 30)}".`);
  return x;
}

/** ship, port, month, days, slime, sensor or diver */
export function readReadings(text: string): Reading[] {
  const all = rows(text);
  const body = all[0]?.[0].toLowerCase() === "ship" ? all.slice(1) : all;
  const skip = all.length - body.length;
  if (!body.length) throw new Error("There is no reading in the box.");
  return body.map((c, i) => {
    const line = i + 1 + skip;
    if (c.length < 5) throw new Error(`Line ${line}: needs ship, port, month, days and slime, separated by commas.`);
    const source = (c[5] || "sensor").toLowerCase();
    if (source !== "sensor" && source !== "diver") throw new Error(`Line ${line}: the last column is "sensor" or "diver".`);
    return { id: `R${i + 1}`, ship: c[0], port: c[1], month: num(c[2], "the month", line), days: num(c[3], "days", line), slime: num(c[4].replace("%", ""), "slime", line), source };
  });
}

/** name, mean temperature, swing, warmest month, food, strongest dose allowed */
export function readPorts(text: string): Port[] {
  const all = rows(text);
  const body = all[0]?.[0].toLowerCase() === "port" ? all.slice(1) : all;
  const skip = all.length - body.length;
  if (!body.length) throw new Error("There is no port in the box.");
  return body.map((c, i) => {
    const line = i + 1 + skip;
    if (c.length < 5) throw new Error(`Line ${line}: needs port, temperature, swing, warmest month and food, separated by commas.`);
    const limit = (c[5] || "high").toLowerCase() as Dose;
    if (!DOSES.includes(limit)) throw new Error(`Line ${line}: the strongest dose is off, low, medium or high.`);
    return { name: c[0], mean_temp: num(c[1], "the temperature", line), swing: num(c[2], "the swing", line), warmest: num(c[3], "the warmest month", line), food: num(c[4], "food", line), limit };
  });
}

export const readingsText = (r: Reading[]) => ["ship,port,month,days,slime,source", ...r.map((x) => [x.ship, x.port, x.month, x.days, x.slime, x.source].join(","))].join("\n");
export const portsText = (p: Port[]) => ["port,mean_temp,swing,warmest_month,food,strongest_dose", ...p.map((x) => [x.name, x.mean_temp, x.swing, x.warmest, x.food, x.limit].join(","))].join("\n");

export function nextId(readings: Reading[]): string {
  let n = readings.length + 1;
  while (readings.some((r) => r.id === `R${n}`)) n++;
  return `R${n}`;
}
