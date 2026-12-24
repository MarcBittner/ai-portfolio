import type { Fact } from "../shared/model";
import { sameFacts } from "../shared/plan";

export interface Verdict {
  ref: string;
  ok: boolean;
  note: string;
}
interface Job {
  facts: Fact[];
  readyAt: number;
  verdict: Verdict;
}

const KEEP = 2000;

/**
 * Stands in for an identity provider's sandbox. Like the real ones, it takes its outcome from
 * the test number: 9001 answers late, 9002 does not match. Asking again for the same facts
 * returns the check already started instead of paying for a second one.
 */
export class IdentityVendor {
  private jobs = new Map<string, Job>();
  started = 0;

  constructor(private slowMs = 2000, private deadlineMs = 1200) {}

  /** Null when the answer did not arrive within the deadline. */
  async check(key: string, facts: Fact[]): Promise<Verdict | null> {
    let job = this.jobs.get(key);
    if (!job || !sameFacts(job.facts, facts)) {
      this.started += 1;
      const number = facts.find((f) => f.key === "tax4" || f.key === "ein")?.value.slice(-4);
      const ok = number !== "9002";
      job = {
        facts,
        readyAt: Date.now() + (number === "9001" ? this.slowMs : 0),
        verdict: { ref: `chk-${crypto.randomUUID().slice(0, 8)}`, ok, note: ok ? "" : "The name and number do not match the tax record. Correct one of them, then check again." },
      };
      this.jobs.delete(key);
      this.jobs.set(key, job);
      if (this.jobs.size > KEEP) this.jobs.delete(this.jobs.keys().next().value!);
    }
    const wait = job.readyAt - Date.now();
    if (wait > 0) await new Promise((r) => setTimeout(r, Math.min(wait, this.deadlineMs)));
    return wait > this.deadlineMs ? null : job.verdict;
  }
}
