import { useEffect, useState } from "react";
import { DEFAULT_LIMITS } from "./guidelines";
import { CURRENT_RULE, DEFAULT_GUARDRAILS } from "./rules";
import type { Answers, Guardrails, Limits, Rule, Submission } from "./types";

export type SetName = "triage" | "renewals";
export interface Work {
  answers: Answers;
  /** Facts in the order they were answered, so the last answer can be undone. */
  order: (keyof Answers)[];
  confirmed: boolean;
}
export interface Own {
  text: string;
  submission: Submission;
  reader: { kind: "model" | "rules"; label: string; note: string };
  by: string[];
  dropped: { fact: string; value: string; quote: string; why: string }[];
}
export interface State {
  set: SetName;
  shared: Rule;
  exception: Partial<Rule>;
  limits: Limits;
  guardrails: Guardrails;
  work: Record<string, Work>;
  own: Own | null;
}

export const NO_WORK: Work = { answers: {}, order: [], confirmed: false };
export const START: State = {
  set: "triage",
  shared: CURRENT_RULE,
  exception: {},
  limits: DEFAULT_LIMITS,
  guardrails: DEFAULT_GUARDRAILS,
  work: {},
  own: null,
};

const KEY = "handoff-rule-desk-1";

function load(): State {
  try {
    return { ...START, ...JSON.parse(sessionStorage.getItem(KEY) ?? "{}") };
  } catch {
    return START;
  }
}

/** Everything a visitor changes stays in their own tab. */
export function useStored() {
  const [state, setState] = useState(load);
  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      // Storage can be off or full. The page still works, it only forgets on reload.
    }
  }, [state]);
  return [state, setState] as const;
}

export function useHash() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => setHash(location.hash);
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return hash.replace(/^#\/?/, "");
}
