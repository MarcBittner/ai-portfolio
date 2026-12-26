import { useEffect, useState } from "react";
import { INCIDENTS } from "../samples";

export type Step = "" | "fixes" | "sheet";
/** `id` is an incident of the samples, or "own" for the reader's captures. */
export type Route = { id: string; round: number; step: Step };

export function parseRoute(hash: string): Route {
  const [id, round, step] = hash.replace(/^#/, "").split("/");
  const known = INCIDENTS.find((i) => i.id === id);
  if (!known && id !== "own") return { id: INCIDENTS[0].id, round: 1, step: "" };
  const wanted = Number(round);
  const most = known ? known.rounds.length : 99;
  return {
    id, round: Number.isInteger(wanted) && wanted >= 1 && wanted <= most ? wanted : 1,
    step: step === "fixes" || step === "sheet" ? step : "",
  };
}

export const routeHash = (r: Route) => `#${r.id}/${r.round}${r.step ? `/${r.step}` : ""}`;
export const go = (r: Route) => {
  window.location.hash = routeHash(r);
};

/** The place in the guided path lives in the address, so back, forward and reload keep it. */
export function useRoute(): Route {
  const [route, set] = useState(() => parseRoute(window.location.hash));
  useEffect(() => {
    const read = () => set(parseRoute(window.location.hash));
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  return route;
}
