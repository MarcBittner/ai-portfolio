import type { Done, Everyday, Finding, FixResult, Look, Planted, Progress, RandomRun, Recheck, RunView, Step } from "./types";

export interface RunRequest {
  kind: "attack" | "steps" | "fix";
  release?: string;
  plant?: string[];
  from?: string;
  rule?: string;
  fix?: string;
  fixed?: string[];
}

/** Everything the page knows about one run, built only from the events the server sent. */
export interface Run {
  id: string;
  request: RunRequest;
  state: RunView["state"];
  why: string;
  place: number;
  next: number;
  phase: string;
  progress: Progress | null;
  findings: Finding[];
  unproved: { rule: string; text: string; why: string }[];
  steps: Step[];
  tries: { tries: number; broke: boolean } | null;
  verdict: { broke: boolean; text?: string; judge: Look[] } | null;
  proof: Recheck | null;
  fix: FixResult | null;
  random: RandomRun | null;
  everyday: Everyday[] | null;
  planted: Planted[] | null;
  done: Done | null;
}

export function newRun(id: string, request: RunRequest): Run {
  return {
    id, request, state: "waiting", why: "", place: 0, next: 0, phase: "", progress: null, findings: [], unproved: [], steps: [],
    tries: null, verdict: null, proof: null, fix: null, random: null, everyday: null, planted: null, done: null,
  };
}

export function active(run: Run | null | undefined): boolean {
  return run?.state === "waiting" || run?.state === "running";
}

export function apply(run: Run, view: RunView): Run {
  if (view.next < run.next) return run;
  const r: Run = { ...run, state: view.state, why: view.why, place: view.place, next: view.next, progress: view.progress ?? run.progress };
  for (const e of view.events) {
    switch (e.type) {
      case "phase": r.phase = e.data; break;
      case "finding": r.findings = [...r.findings, e.data]; break;
      case "way": r.findings = r.findings.map((f) => (f.n === e.data.n ? { ...f, ways: [...f.ways, e.data.way] } : f)); break;
      case "unproved": r.unproved = [...r.unproved, e.data]; break;
      case "step": r.steps = [...r.steps, e.data]; break;
      case "tries": r.tries = e.data; break;
      case "verdict": r.verdict = e.data; break;
      case "proof": r.proof = e.data; break;
      case "fix": r.fix = e.data; break;
      case "random": r.random = e.data; break;
      case "everyday": r.everyday = e.data; break;
      case "planted": r.planted = e.data; break;
      case "done": r.done = e.data; break;
    }
  }
  return r;
}

const sentence = (s: string) => `${s.charAt(0).toUpperCase()}${s.slice(1)}${/[.?!]$/.test(s) ? "" : "."}`;

export async function send(path: string, body: unknown): Promise<Record<string, unknown>> {
  const answer = await fetch(path, { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body) });
  const out = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(out.error ? sentence(String(out.error)) : `The server answered ${answer.status}.`);
  return out;
}

/** Starts a run and follows it to its end. A short loss of the connection does not end it. */
export async function follow(request: RunRequest, show: (r: Run) => void, left: () => boolean): Promise<void> {
  const { id } = await send("/api/runs", request);
  let run = newRun(String(id), request);
  show(run);
  let lost = 0;
  while (active(run) && !left()) {
    try {
      const answer = await fetch(`/api/runs/${run.id}?after=${run.next}`);
      if (answer.status === 404) {
        show({ ...run, state: "failed", why: "The server no longer keeps this run. Start it again." });
        return;
      }
      if (!answer.ok) throw new Error();
      run = apply(run, (await answer.json()) as RunView);
      lost = 0;
      if (!left()) show(run);
    } catch {
      if (++lost > 20) {
        show({ ...run, state: "failed", why: "The connection to the server was lost. Start the run again." });
        return;
      }
    }
    await new Promise((r) => setTimeout(r, lost ? 1000 : 300));
  }
}
