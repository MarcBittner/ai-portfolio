import type { Break, Report, Row, Step, Work } from "./types";

export const KIND: Record<string, string> = {
  user: "AWS user", role: "AWS role", host: "Server", secret: "Secret", github: "GitHub repository", azure: "Azure app", gcp: "GCP service account",
};

export const shortName = (r: Row) => (r.kind === "gcp" ? r.name.split("@")[0] : r.name);

export function headline(r: Report): { ok: boolean; title: string; detail: string } {
  const open = r.gate.filter((g) => !g.ok).length;
  if (r.locked_out) return { ok: true, title: `Locked out at ${r.locked_at}`, detail: `${r.locked_minutes} minutes after the first step began, with ${count(r.steps.length, "step")}. None of the ${r.ways} ways in still works.${open ? ` ${open === 1 ? "1 check is" : `${open} checks are`} still open before production, see below.` : ""}` };
  const early = r.steps.filter((s) => s.undone && !s.closed_by).length;
  const why = early ? ` ${count(early, "step")} came too early or closed too little: the attacker took the access straight back or never lost it.` : "";
  return { ok: false, title: "The attacker is still in", detail: `After ${count(r.steps.length, "step")}, ${r.held_now} of ${r.ways} ways in still work.${why}` };
}

export const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export const breakText = (b: Break) => (b.minutes === null ? `${b.service} is down until you lift this` : `${b.service} restarts, about ${b.minutes} min`);

export function move(plan: string[], at: number, by: number): string[] {
  const to = at + by;
  if (to < 0 || to >= plan.length) return plan;
  const next = [...plan];
  [next[at], next[to]] = [next[to], next[at]];
  return next;
}

/** A shell file with each step's commands, for reading and editing before anyone runs it. */
export function runbook(r: Report): string {
  const head = ["#!/usr/bin/env bash", "# Containment plan. Read each command before you run it. Replace names in CAPITALS.", "set -euo pipefail", ""];
  return [...head, ...r.steps.flatMap((s: Step, i) => [`# Step ${i + 1}, done by ${s.clock}: ${s.label.replace(/\s+/g, " ")}`, ...s.commands, ""])].join("\n");
}

export function restore(text: string | null): Work | null {
  try {
    const w = JSON.parse(text ?? "null");
    const d = w?.documents;
    const ok = d && [d.iam, d.trail, d.estate].every((x) => typeof x === "string") && Array.isArray(w.plan) && w.plan.every((p: unknown) => typeof p === "string");
    return ok ? { documents: { iam: d.iam, trail: d.trail, estate: d.estate }, plan: w.plan } : null;
  } catch {
    return null;
  }
}
