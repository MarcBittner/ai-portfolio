import { type Frac, eq, frac, mul, div } from "./fraction.ts";

export type Unit = { dims: Readonly<Record<string, number>>; factor: Frac; label: string };

const U = new Map<string, Unit>();
const put = (dim: string, factor: Frac, names: string) => {
  const all = names.split(",");
  for (const n of all) U.set(n, { dims: { [dim]: 1 }, factor, label: n });
};
put("length", frac(1, 1000), "mm,millimetre,millimetres,millimeter,millimeters");
put("length", frac(1, 100), "cm,centimetre,centimetres,centimeter,centimeters");
put("length", frac(1), "m,metre,metres,meter,meters");
put("length", frac(1000), "km,kilometre,kilometres,kilometer,kilometers");
put("length", frac(254, 10000), "inch,inches");
put("length", frac(3048, 10000), "ft,foot,feet");
put("length", frac(9144, 10000), "yard,yards");
put("mass", frac(1), "g,gram,grams");
put("mass", frac(1000), "kg,kilogram,kilograms,kilos");
put("volume", frac(1, 1000), "ml,millilitre,millilitres,milliliter,milliliters");
put("volume", frac(1), "l,litre,litres,liter,liters");
put("time", frac(1), "second,seconds,sec");
put("time", frac(60), "min,mins,minute,minutes");
put("time", frac(3600), "h,hour,hours");
put("time", frac(86400), "day,days");
put("time", frac(604800), "week,weeks");
put("dollar", frac(1), "$,dollar,dollars");
put("dollar", frac(1, 100), "¢,cent,cents");
put("euro", frac(1), "€,euro,euros");
put("sterling", frac(1), "£");
put("temperature", frac(1), "°,°c,degree,degrees");

export const MONEY = new Set(["$", "€", "£"]);

export function unitOf(word: string): Unit | null {
  const power = word.endsWith("²") ? 2 : word.endsWith("³") ? 3 : 1;
  const u = U.get(power > 1 ? word.slice(0, -1) : word);
  if (!u) return null;
  return power > 1 ? raise(u, power, word) : u;
}

export function raise(u: Unit, power: number, label?: string): Unit {
  let factor = frac(1);
  for (let i = 0; i < power; i++) factor = mul(factor, u.factor);
  const dims = Object.fromEntries(Object.entries(u.dims).map(([k, v]) => [k, v * power]));
  return { dims, factor, label: label ?? `${power === 2 ? "square" : "cubic"} ${u.label}` };
}

export function combine(a: Unit | null, b: Unit | null, sign: 1 | -1): { unit: Unit | null; scale: Frac } {
  const dims: Record<string, number> = { ...(a?.dims ?? {}) };
  for (const [k, v] of Object.entries(b?.dims ?? {})) dims[k] = (dims[k] ?? 0) + sign * v;
  for (const k of Object.keys(dims)) if (dims[k] === 0) delete dims[k];
  const fa = a?.factor ?? frac(1);
  const fb = b?.factor ?? frac(1);
  const factor = sign === 1 ? mul(fa, fb) : div(fa, fb);
  if (Object.keys(dims).length === 0) return { unit: null, scale: factor };
  const label =
    a && b && sign === 1
      ? a.label === b.label && Object.keys(a.dims).length === 1 ? (/^[a-z]{1,2}$/.test(a.label) ? `${a.label}²` : `square ${a.label}`) : `${a.label} × ${b.label}`
      : a && b ? `${a.label} per ${b.label}` : (a ?? b)!.label;
  return { unit: { dims, factor, label }, scale: frac(1) };
}

export function sameDims(a: Unit, b: Unit): boolean {
  const keys = new Set([...Object.keys(a.dims), ...Object.keys(b.dims)]);
  for (const k of keys) if ((a.dims[k] ?? 0) !== (b.dims[k] ?? 0)) return false;
  return true;
}

export const sameUnit = (a: Unit, b: Unit) => sameDims(a, b) && eq(a.factor, b.factor);
