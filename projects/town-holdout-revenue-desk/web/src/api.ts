export interface Read { source: "model" | "rules"; label: string; note: string; readings: { id: number; job: "date" | "steady" | "news"; words: string }[]; left: { id: number; why: string }[] }

export async function readAnswers(texts: string[]): Promise<Read> {
  const r = await fetch("/api/read-answers", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ answers: texts.map((text, id) => ({ id, text })) }), signal: AbortSignal.timeout(40_000) });
  if (!r.ok) throw new Error(`The server answered ${r.status}`);
  return (await r.json()) as Read;
}
