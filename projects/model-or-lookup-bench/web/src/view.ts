import type { Plan, Repeated, Rule, Setup, State, Step } from "./types";

export const euro = (n: number, digits = 0) =>
  `€${n.toLocaleString("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const count = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-GB")} ${n === 1 ? one : many}`;

export const fresh = (s: Setup): State => ({ rules: [], opened: [], money: { ...s.money }, steps: structuredClone(s.steps) });

/** On a phone an answer can land below the screen: bring its top up. Where its start is already in sight, nothing moves. */
export const intoView = (el: HTMLElement | null) => {
  if (el && el.getBoundingClientRect().top > innerHeight - 260) el.scrollIntoView({ behavior: "smooth", block: "start" });
};

const sameKey = (a: Rule, b: Rule) => a.kind === b.kind && a.customer === b.customer && a.written === b.written;
export const addRule = (rules: Rule[], r: Rule) => [...rules.filter((x) => !sameKey(x, r)), r];
export const dropRule = (rules: Rule[], r: Rule) => rules.filter((x) => !sameKey(x, r));

/** Two quick presses on the same button open the month once. */
export const openMonth = (s: State, month: number): State =>
  s.opened.some((o) => o.month === month) ? s : { ...s, opened: [...s.opened, { month, rules: s.rules }] };

/** The form starts with the tempting version, a rule for everybody, so that the test can show what it breaks. */
export const firstTry = (r: Repeated): Rule => ({ kind: r.kind, customer: null, written: r.written || null, enter: r.enter });

export type Next =
  | { do: "mistake"; found: Repeated; title: string; text: string; button: string }
  | { do: "check"; month: number; title: string; text: string; button: string }
  | { do: "sheet"; title: string; text: string; button: string };

export function next(p: Plan): Next {
  const r = p.repeated[0];
  if (r) {
    const n = r.orders.length;
    const all = r.model_too === n ? `all ${n}` : `${r.model_too} of them`;
    const habit = r.kind === "item"
      ? `${r.name} writes ${r.written} and the sales desk enters ${r.enter}.`
      : `${r.name} writes the month first, and the text rule reads the day first.`;
    const model = r.model_too
      ? ` The model gets ${all} wrong too: the reason is in no mail, so reading better cannot help. Somebody has to ask the desk.`
      : " The model did not enter these wrong. A rule only the desk could tell you may still be the cheaper fix, so test it.";
    return { do: "mistake", found: r, title: `One mistake, ${n} times`, text: habit + model, button: "Open this mistake" };
  }
  const left = p.unopened[0];
  const name = (i: number) => p.months[i].name;
  if (!p.proven && left !== undefined)
    return { do: "check", month: left, title: "Not proven yet", button: `Check on ${name(left)}`,
      text: `The rules were written while looking at ${p.basis.join(" and ")}. See if they hold on ${p.months[left].orders} orders nobody has opened.` };
  if (!p.proven)
    return { do: "sheet", title: "No unopened month is left", button: "Open the client sheet",
      text: "A rule changed after the last check, so these numbers prove nothing. Run it beside the desk on new orders before it goes live." };
  const moved = p.changed.length ? ` ${count(p.changed.length, "step")} got a different answer than proposed.` : " Every step held.";
  return { do: "sheet", title: `Checked on ${p.basis.join(" and ")}`, button: "Open the client sheet",
    text: `The rules were fixed before these ${p.orders} orders were opened.${moved}` };
}

export function readSaved(raw: string | null, setup: Setup): State {
  const clean = fresh(setup);
  try {
    const s = JSON.parse(raw ?? "null");
    if (!Array.isArray(s?.rules) || !Array.isArray(s?.opened)) return clean;
    for (const k of Object.keys(clean.money) as (keyof State["money"])[])
      if (Number.isFinite(s.money?.[k])) clean.money[k] = s.money[k];
    for (const id of Object.keys(clean.steps) as Step["id"][])
      for (const k of Object.keys(clean.steps[id]) as (keyof State["steps"]["po"])[])
        if (Number.isFinite(s.steps?.[id]?.[k])) clean.steps[id][k] = s.steps[id][k];
    return { ...clean, rules: s.rules, opened: s.opened };
  } catch {
    return clean;
  }
}
