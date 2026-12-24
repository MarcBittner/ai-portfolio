import type { Block, Check, Draft, Exported, Label, ModelRead, Overview, Pair, Recheck, Sample } from "./types";

async function ask(path: string, body?: unknown): Promise<{ status: number; data: any }> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your labels are kept in this browser. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok && !(r.status === 409 && data?.blocks)) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  }
  return { status: r.status, data };
}

const only = ({ question, a, b, as_of, rulings, model_claims }: Pair): Pair => ({ question, a, b, as_of, rulings, model_claims });

export const getSample = async (): Promise<Sample> => (await ask("/api/sample")).data;
export const readSources = async (sources_text: string | null): Promise<Overview> => (await ask("/api/sources", { sources_text })).data;
export const check = async (pair: Pair, sources_text: string | null): Promise<Check> =>
  (await ask("/api/check", { pair: only(pair), sources_text })).data;
export const modelRead = async (pair: Pair, sources_text: string | null): Promise<ModelRead> =>
  (await ask("/api/model-read", { pair: only(pair), sources_text })).data;
export const saveLabel = async (label: Draft, sources_text: string | null): Promise<{ ok: boolean; blocks: Block[]; label?: Label; holds_now?: boolean }> =>
  (await ask("/api/label", { label, sources_text })).data;
export const recheck = async (labels: Label[], sources_text: string | null): Promise<Recheck[]> =>
  (await ask("/api/recheck", { labels, sources_text })).data;
export const exportLabels = async (labels: Label[], sources_text: string | null): Promise<Exported> =>
  (await ask("/api/export", { labels, sources_text })).data;
