import type { Gap, Outcome, Reading, Report, Sample, Sources, Version } from "./types";
import { answer, lineAt } from "./view";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server cannot be reached. Your code is still here; try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) {
    throw new Error(data?.error ?? `The server answered ${r.status}. Try again.`);
  }
  return data as T;
}

export const loadSamples = () => call<Sample[]>("/api/samples");

export const check = (s: Sources) => call<Report>("/api/check", { before: s.before, after: s.after, tests: s.tests });

export const addTest = (tests: string, gap: Gap, expected: Outcome) =>
  call<{ tests: string }>("/api/tests", {
    tests, method: gap.method, call: gap.call, kind: expected.kind, expected: expected.java, imports: gap.imports,
  }).then((r) => r.tests);

export const readTicket = (s: Sources, v: Version, gap: Gap) =>
  call<Reading>("/api/ticket", {
    ticket: s.ticket, line: lineAt(s.after, v.line), otherLine: v.lineAfter, call: gap.call,
    params: Object.fromEntries(gap.params.map((p) => [p.name, p.value])),
    codeAnswer: answer(gap.code), otherAnswer: answer(gap.other),
  });
