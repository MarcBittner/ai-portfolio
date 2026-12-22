export type Row = {
  id: number; name: string; legacy: string; legacyGroup: number; modern: string;
  modernGroup: number; modernReason: string; area: string | null;
};
export type Difference = {
  area: string; title: string; policy: string; finding: string; newServiceWrong: boolean;
  affected: number; examples: string[]; resolved: boolean; resolution: string | null;
};
export type EventRow = { id: number; summary: string; status: "PENDING" | "DELIVERED" | "PARKED"; attempts: number };
export type State = {
  total: number; matching: number; open: number; routedToNew: boolean; downstreamUp: boolean;
  differences: Difference[]; rows: Row[]; events: EventRow[];
};

export async function call(path: string, body?: unknown): Promise<State> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new Error(problem?.detail ?? `Request failed (${response.status})`);
  }
  return response.json();
}
