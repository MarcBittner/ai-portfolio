import { atom } from "jotai";
import type { Analysis, Audit, Config, EvalReport } from "./types";

export const sidAtom = atom(`s-${Math.random().toString(36).slice(2, 10)}`);
export const configAtom = atom<Config | null>(null);
export const textAtom = atom("");
export const providerAtom = atom<"offline" | "llm">("offline");
export const simulateBadAtom = atom(false);
export const analysisAtom = atom<Analysis | null>(null);
export const busyAtom = atom(false);
export const errorAtom = atom<string | null>(null);
export const tabAtom = atom<"match" | "eval" | "audit">("match");
export const selectedIdAtom = atom<string | null>(null);
export const evalAtom = atom<EvalReport | null>(null);
export const auditAtom = atom<Audit | null>(null);

export const selectedRowAtom = atom((get) => {
  const a = get(analysisAtom);
  const id = get(selectedIdAtom);
  return a?.rows.find((r) => r.id === id) ?? null;
});
