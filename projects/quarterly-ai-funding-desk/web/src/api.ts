import type { Agenda, Brief, Desk, Plan } from "./types";

export class Refused extends Error {
  constructor(public problems: string[]) { super(problems.join(" ")); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The desk did not answer. Your numbers are kept in this browser. Try again in a moment."]);
  }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data as T;
  throw new Refused(data?.problems ?? [`The desk could not answer (${r.status}). Your numbers are kept. Try again in a moment.`]);
}

const inputs = (d: Desk) => ({ ...d.agenda, recorded: d.recorded });
export const getSample = () => call<Agenda>("/api/sample");
export const getPlan = (d: Desk) => call<Plan>("/api/plan", inputs(d));
export const getBrief = (d: Desk) => call<Brief>("/api/brief", { ...inputs(d), recorded: null });
export const readTable = (text: string) => call<Pick<Agenda, "asks" | "processes">>("/api/sheet", { text });
export const writeTable = (d: Desk) => call<{ text: string }>("/api/sheet/text", { ...inputs(d), recorded: null });
