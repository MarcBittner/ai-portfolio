import type { Store } from "./store";

export const ACTIVITIES = ["fetch_video", "extract_frames", "detect_defects", "score_risk", "wait_for_review", "publish_report"] as const;
export type Activity = (typeof ACTIVITIES)[number];

export type Event = { activity: Activity; attempt: number; result: "ok" | "failed" | "waiting"; detail: string };
export type Run = { id: string; segmentId: string; status: "waiting_for_review" | "completed" | "failed"; events: Event[] };

const MAX_ATTEMPTS = 4;

/**
 * An in-process workflow shaped like a Temporal one: ordered activities, bounded retries,
 * and a durable wait that only a human review signal releases.
 */
export class Workflows {
  private runs: Run[] = [];
  private counter = 0;

  constructor(private store: Store) {}

  start(segmentId: string, failures = 0): Run {
    const run: Run = { id: `run-${++this.counter}`, segmentId, status: "waiting_for_review", events: [] };
    for (const activity of ACTIVITIES.slice(0, 4)) {
      const failTimes = activity === "detect_defects" ? failures : 0;
      let attempt = 1;
      for (; attempt <= Math.min(failTimes, MAX_ATTEMPTS); attempt++) {
        run.events.push({ activity, attempt, result: "failed", detail: `inference worker timed out; retry after ${2 ** (attempt - 1)} s` });
      }
      if (attempt > MAX_ATTEMPTS) {
        run.status = "failed";
        break;
      }
      run.events.push({ activity, attempt, result: "ok", detail: this.detail(activity, segmentId) });
    }
    this.runs = [...this.runs.slice(-49), run];
    if (run.status !== "failed") this.advance(run);
    return run;
  }

  /** Review signal: any run waiting on this segment re-checks whether it may publish. */
  signal(segmentId: string): void {
    for (const run of this.runs) if (run.segmentId === segmentId && run.status === "waiting_for_review") this.advance(run);
  }

  get(id: string): Run | undefined {
    return this.runs.find((r) => r.id === id);
  }

  clear(): void {
    this.runs = [];
  }

  private advance(run: Run): void {
    const open = this.store.findingsFor(run.segmentId).filter((f) => f.status === "unreviewed").length;
    run.events = run.events.filter((e) => e.result !== "waiting");
    if (open) {
      run.events.push({ activity: "wait_for_review", attempt: 1, result: "waiting", detail: `${open} AI label(s) need a reviewer` });
      return;
    }
    run.events.push({ activity: "wait_for_review", attempt: 1, result: "ok", detail: "every label reviewed" });
    run.events.push({ activity: "publish_report", attempt: 1, result: "ok", detail: "condition report published" });
    run.status = "completed";
  }

  private detail(activity: Activity, segmentId: string): string {
    if (activity === "fetch_video") return "synthetic inspection footage loaded";
    if (activity === "extract_frames") return "wall unrolled into a 720 x 120 strip";
    const n = this.store.findingsFor(segmentId).length;
    return activity === "detect_defects" ? `${n} candidate defect(s)` : "likelihood x consequence computed";
  }
}
