import type { Board, Chart, Example, Own, Roster, Service, Suggestion } from "./types";

async function call(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Try again in a moment.");
  }
  if (!r.ok) throw new Error(problem(await r.json().catch(() => null), r.status));
  return r;
}

export function problem(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]) {
    const field = (detail[0].loc ?? []).filter((x: unknown) => x !== "body").join(" ");
    return `${field}: ${detail[0].msg}`;
  }
  return `The server refused the request (${status}).`;
}

type Whole = { services: Service[]; roster: Roster; own: Own | null };

export const api = {
  sample: async () => (await call("/api/sample")).json() as Promise<{ services: Service[]; roster: Roster; model: boolean }>,
  example: async () => (await call("/api/example")).json() as Promise<Example>,
  replay: async (b: Whole) => (await call("/api/replay", b)).json() as Promise<Board>,
  note: async (b: Whole) => (await call("/api/note", b)).text(),
  chart: async (service: Service, own: Own | null, incident: string, monitor: string) =>
    (await call("/api/chart", { service, own, incident, monitor })).json() as Promise<Chart>,
  suggest: async (service: Service, own: Own | null, incident: string) =>
    (await call("/api/suggest", { service, own, incident })).json() as Promise<Suggestion>,
};
