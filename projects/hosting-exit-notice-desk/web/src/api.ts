import type { Improved, Plan, Result } from "./types";

export class Refused extends Error {
  constructor(public errors: string[]) {
    super(errors[0]);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused(["The server did not answer. Your plan is kept in this browser. Try again."]);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    throw new Refused(data?.errors ?? [`The server answered ${response.status}. Your plan is kept in this browser. Try again.`]);
  }
  return data as T;
}

export const getSample = () => call<Plan>("/api/sample");
export const decide = (plan: Plan) => call<Result>("/api/decide", plan);
export const improve = (plan: Plan) => call<Improved>("/api/improve", plan);
export const exportLists = (plan: Plan) => call<{ environments_csv: string; finished_csv: string }>("/api/export", plan);
export const importLists = (plan: Plan, environments_csv: string, finished_csv: string) =>
  call<Plan>("/api/import", { plan, environments_csv, finished_csv });
