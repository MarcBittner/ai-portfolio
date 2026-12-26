export type Layer = "storage" | "wire" | "nic_slot" | "path" | "gpu_slot";
export type Owner = "server" | "network" | "platform" | "storage";

export type Finding = {
  id: string; layer: Layer; owner: Owner; title: string; why: string; fix: string; blocks: boolean;
  evidence: { line: number; text: string }[];
};
export type Step = Finding & { after: number; alone: number };
export type Gpu = {
  gpu: number; nic: string; ceiling: number; captured_ceiling: number; held_by: Layer; measured: number | null;
  fit: "explained" | "unexplained" | "above the ceiling" | "not measured"; shares: Partial<Record<Layer, number>>;
};
export type Report = {
  name: string; promise: number; needed_ceiling: number; reaches: number; headline: string; detail: string;
  signable: boolean; reachable: boolean; best_promise: number; design_limit: Layer; wait_days: number;
  gpus: Gpu[]; layers: Record<Layer, string>; plan: Step[]; blockers: Finding[]; leave: Finding[];
  gates: { key: string; ok: boolean; label: string; detail: string }[];
  changes: { id: string; when: string; note: string; status: string; line: number }[];
  partners: Record<Owner, { name: string; lead_days: number }>;
  files: Partial<Record<"host" | "switch" | "kubelet", string>>;
  messages: { owner: Owner; name: string; text: string }[];
  assumed: string[]; fingerprint: string; captured: string | null;
};
export type Samples = { design: string; collector: string; runs: { key: string; name: string; note: string; capture: string }[] };
export type Ask = { design: string; capture: string; promise: number | null; assume: string[] };

async function read<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server did not answer. It may be waking up. Press Try again.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof body?.detail === "string" ? body.detail : `The server refused this (${res.status}). Press Try again.`);
  if (!body) throw new Error("The answer was cut off. Press Try again.");
  return body as T;
}

const post = (ask: Ask, signal?: AbortSignal): RequestInit => ({
  method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(ask),
});

export const getSamples = () => read<Samples>("/api/samples");
export const analyze = (ask: Ask, signal: AbortSignal) => read<Report>("/api/analyze", post(ask, signal));
export const sign = (ask: Ask) => read<{ fingerprint: string; sheet: string }>("/api/sign", post(ask));
