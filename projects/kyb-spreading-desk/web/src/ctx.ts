import { createContext, useContext } from "react";
import type { Boot, Detail, Summary } from "./types";

export type Tab = "cases" | "workflow" | "api" | "eng";
export type Sub = "overview" | "spread" | "source" | "memo" | "trace" | "audit";
export interface Nav { tab: Tab; caseId: string; sub: Sub; line?: number }

export interface Ctx {
  boot: Boot;
  cases: Summary[];
  detail: Detail | null;
  nav: Nav;
  go: (n: Partial<Nav>) => void;
  reload: (id?: string) => Promise<void>;
  setDetail: (d: Detail) => void;
  setCases: (c: Summary[]) => void;
  setBoot: (b: Boot) => void;
  mark: (id: string) => void;
  busy: string;
  setBusy: (s: string) => void;
  toast: (s: string) => void;
}

export const AppCtx = createContext<Ctx | null>(null);
export function useApp(): Ctx {
  const c = useContext(AppCtx);
  if (!c) throw new Error("no context");
  return c;
}
