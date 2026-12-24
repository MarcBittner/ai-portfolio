"use client";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { LessonState } from "@/pipeline/night.ts";
import type { Verdict } from "@/proof/types.ts";

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? { cache: "no-store" } : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  const data = await res.json().catch(() => ({ error: `The server answered ${res.status}.` }));
  if (!res.ok) throw new Error(data.error ?? `The server answered ${res.status}.`);
  return data as T;
}

const LOOK = {
  main: "bg-ink text-sheet hover:bg-[#2d374d] border-ink",
  plain: "bg-sheet text-ink hover:bg-white border-line",
  pen: "bg-sheet text-pen hover:bg-pen-bg border-pen/40",
};
export function Button({ look = "plain", className = "", ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { look?: keyof typeof LOOK }) {
  return <button type="button" {...p} className={`min-h-11 rounded-md border px-4 py-2 text-[15px] font-medium transition-colors disabled:opacity-50 ${LOOK[look]} ${className}`} />;
}

export const STATE: Record<LessonState, { text: string; look: string }> = {
  waiting: { text: "not started", look: "border-line text-soft" },
  writing: { text: "writing", look: "border-blue/30 bg-blue-bg text-blue" },
  proving: { text: "proving", look: "border-blue/30 bg-blue-bg text-blue" },
  repairing: { text: "repairing", look: "border-pen/30 bg-pen-bg text-pen" },
  ready: { text: "ready", look: "border-tick/30 bg-tick-bg text-tick" },
  reserve: { text: "reserve lesson", look: "border-ink/30 bg-ink/8 text-ink" },
  person: { text: "needs a person", look: "border-ask/40 bg-ask-bg text-ask" },
};
export const Chip = ({ look, children }: { look: string; children: ReactNode }) => <span className={`inline-block whitespace-nowrap rounded border px-2 py-0.5 text-[13px] font-medium ${look}`}>{children}</span>;
export const StateChip = ({ state }: { state: LessonState }) => <Chip look={STATE[state].look}>{STATE[state].text}</Chip>;

const VERDICT: Record<Verdict, { text: string; look: string }> = {
  right: { text: "right", look: "border-tick/30 bg-tick-bg text-tick" },
  wrong: { text: "wrong", look: "border-pen/30 bg-pen-bg text-pen" },
  not_checked: { text: "not checked", look: "border-ask/40 bg-ask-bg text-ask" },
  words: { text: "no number", look: "border-line text-soft" },
};
/** A choice that is not the answer is no mistake, but "right" beside it would say that it is the answer. */
export const VerdictChip = ({ verdict, choice = false }: { verdict: Verdict; choice?: boolean }) => <Chip look={VERDICT[verdict].look}>{choice && verdict === "right" ? "fine" : VERDICT[verdict].text}</Chip>;

export const Section = ({ id, title, intro, children }: { id: string; title: string; intro: ReactNode; children: ReactNode }) => (
  <section id={id} className="min-w-0 border-t border-line pt-8">
    <h2 className="text-2xl font-semibold">{title}</h2>
    <p className="mt-2 max-w-[70ch] text-soft">{intro}</p>
    <div className="mt-5">{children}</div>
  </section>
);
export const Fail = ({ text }: { text: string | null }) => (text ? <p role="alert" className="mt-3 rounded-md border border-pen/40 bg-pen-bg px-3 py-2 text-pen">{text}</p> : null);
export const n = (x: number) => x.toLocaleString("en-US");
export const childName = (c: number) => `Child ${String(c).padStart(2, "0")}`;
export const plural = (x: number, one: string, many = `${one}s`) => `${n(x)} ${x === 1 ? one : many}`;
