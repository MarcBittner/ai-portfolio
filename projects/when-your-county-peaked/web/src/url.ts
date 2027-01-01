/** The choice and the step stand in the address, so a link opens the same view. */
import { type Model, YEARS } from "./atlas";

export type View = { county: string | null; step: number; decade: number | null; state: string | null };

export function readUrl(model: Model, query: string): View {
  const q = new URLSearchParams(query);
  const county = q.get("county"), state = q.get("state");
  const step = Number(q.get("step")), decade = Number(q.get("decade"));
  return {
    county: county && model.index.has(county) ? county : null,
    step: step === 1 || step === 2 ? step : 0,
    decade: YEARS.includes(decade) ? decade : null,
    state: state && model.states.includes(state) ? state : null,
  };
}

export function writeUrl(view: View): string {
  const q = new URLSearchParams();
  if (view.county) q.set("county", view.county);
  if (view.step) q.set("step", String(view.step));
  if (view.decade) q.set("decade", String(view.decade));
  if (view.state) q.set("state", view.state);
  const text = q.toString();
  return text ? `?${text}` : "";
}
