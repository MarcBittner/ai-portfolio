export type Call = "raises" | "lowers" | "unclear";
export interface Cell { group: string; video: string; lift: number; low: number; high: number; call: Call }
export interface Test { people: number; videos: string[]; groups: string[]; notes: string[]; cells: Cell[]; uncorrected: number; digest: string }
export interface Build { id: string; name: string; change: string }
export interface Setup { builds: Build[]; draws: number; chunks: number; draws_per_chunk: number; max_workers: number; test: Test; csv: string }
export interface Chunk { number: number; state: "waiting" | "leased" | "done"; worker: number | null; tries: number }
export interface Step { state: "running" | "pass" | "fail"; text: string }
export interface Flip { group: string; video: string; from: Call; to: Call }
export interface Checked { build: string; ok: boolean; flips: Flip[]; shift: number; moved: number; cells: Cell[]; speed: { seconds: number; reference_seconds: number; production_seconds: number } }
export interface Ran { build: string; workers: number; kill: boolean; draws: number; different: number; digest: string; seconds: number; cells: Cell[] }
export interface Job<T> { status: "waiting" | "running" | "done" | "failed"; ahead: number; steps: Record<string, Step>; chunks: Chunk[]; result: T | null; error: string | null }
export interface Order { action: "open" | "run" | "check"; build?: string; workers?: number; kill?: boolean; csv?: string }

class NoAnswer extends Error {}

async function ask<T>(path: string, body?: object): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(path, { signal: AbortSignal.timeout(60_000), ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
  } catch {
    throw new NoAnswer("The server does not answer. Try again in a moment.");
  }
  const data = await answer.json().catch(() => ({}));
  if (answer.ok) return data as T;
  throw new Error(typeof data.detail === "string" ? data.detail : "The server refused this. Check the file and try again.");
}

export const setup = () => ask<Setup>("/api/setup");

/** Places a job and follows it to its end. `watch` sees each state on the way. */
export async function work<T>(order: Order, watch: (job: Job<T>) => void, live: () => boolean): Promise<T | undefined> {
  const { id } = await ask<{ id: string }>("/api/jobs", order);
  let missed = 0;
  while (live()) {
    let job: Job<T>;
    try {
      job = await ask<Job<T>>(`/api/jobs/${id}`);
      missed = 0;
    } catch (e) {
      // A phone can lose its connection for a moment while the job goes on.
      if (!(e instanceof NoAnswer) || ++missed > 4) throw e;
      await new Promise((next) => setTimeout(next, 1000));
      continue;
    }
    if (!live()) return undefined;
    watch(job);
    if (job.status === "failed") throw new Error(job.error ?? "The job failed.");
    if (job.status === "done") return job.result!;
    await new Promise((next) => setTimeout(next, 150));
  }
  return undefined;
}
