import type { Answer, Fleet, Found, Sample } from "./types";

/** The server looked at the data and said no. Sending the same again will not help. */
export class Refused extends Error {}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000) });
  } catch {
    throw new Error("The server did not answer. Nothing on this page was lost. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (data?.reason && r.status < 500) throw new Refused(data.reason);
  if (!r.ok || !data) throw new Error("The server could not answer. Try again in a moment.");
  return data as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const getPlan = ({ ports, ships, costs, readings }: Fleet) => call<Answer>("/api/plan", { ports, ships, costs, readings });
export const readReport = (text: string, ports: string[]) => call<Found>("/api/report", { text, ports });
