/** The picture is one tab stop. Arrows go from state to state, Enter goes in, Escape comes out. */
import type { Model } from "./atlas";
import { countySentence, n } from "./text";

export type Nav = { level: "idle" | "state" | "county"; state: number; place: number };
export const startNav = (): Nav => ({ level: "idle", state: 0, place: 0 });

const STEPS: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

export function keyStep(model: Model, nav: Nav, key: string): { nav: Nav; handled: boolean; choose?: number } {
  const wrap = (value: number, size: number) => (value + size) % size;
  const counties = model.byState[nav.state];
  if (key in STEPS) {
    if (nav.level === "idle") return { nav: { ...nav, level: "state" }, handled: true };
    return {
      handled: true,
      nav: nav.level === "state"
        ? { ...nav, state: wrap(nav.state + STEPS[key], model.states.length), place: 0 }
        : { ...nav, place: wrap(nav.place + STEPS[key], counties.length) },
    };
  }
  if (key === "Enter" || key === " ") {
    if (nav.level === "county") return { nav, handled: true, choose: counties[nav.place] };
    return { nav: { ...nav, level: nav.level === "idle" ? "state" : "county", place: 0 }, handled: true };
  }
  if (key === "Escape" && nav.level !== "idle") {
    return { nav: { ...nav, level: nav.level === "county" ? "state" : "idle" }, handled: true };
  }
  return { nav, handled: false };
}

export function announce(model: Model, nav: Nav): string {
  if (nav.level === "idle") return "";
  const counties = model.byState[nav.state];
  if (nav.level === "county") return countySentence(model.counties[counties[nav.place]]);
  const past = counties.filter((i) => model.counties[i].top < 2020).length;
  return `${model.states[nav.state]}: ${n(past)} of ${n(counties.length)} counties are past their peak. ` +
    "Press Enter for its counties.";
}
