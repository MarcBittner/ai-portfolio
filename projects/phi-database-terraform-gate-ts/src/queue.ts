import { draftFix, review, verify } from "./rules";
import { SAMPLES } from "./samples";
import { Finding, Plan } from "./types";

export type Author = "human" | "agent";
export type Status = "queued" | "ready" | "ejected" | "merged";

export interface Entry {
  id: number;
  title: string;
  author: Author;
  plan: Plan;
  status: Status;
  findings: Finding[];
  revisions: number;
  approver?: string;
}

export class QueueError extends Error {
  constructor(
    message: string,
    readonly code: 404 | 409 | 422,
  ) {
    super(message);
  }
}

const MAX_ENTRIES = 20;

const SEED: [string, Author][] = [
  ["public", "agent"],
  ["safe", "human"],
  ["replica", "agent"],
  ["newdb", "human"],
  ["rename", "agent"],
];

export class MergeQueue {
  private entries: Entry[] = [];
  private nextId = 1;

  list(): { entries: Entry[]; counts: Record<Status, number>; agent_share: number } {
    const counts: Record<Status, number> = { queued: 0, ready: 0, ejected: 0, merged: 0 };
    for (const e of this.entries) counts[e.status]++;
    const agents = this.entries.filter((e) => e.author === "agent").length;
    return { entries: this.entries, counts, agent_share: this.entries.length ? Math.round((100 * agents) / this.entries.length) : 0 };
  }

  seed(): void {
    this.entries = [];
    this.nextId = 1;
    for (const [key, author] of SEED) this.enqueue(SAMPLES[key].title, author, SAMPLES[key].plan);
  }

  enqueue(title: string, author: Author, plan: Plan): Entry {
    review(plan);
    if (this.entries.length >= MAX_ENTRIES) throw new QueueError("the demo queue is full; reseed it", 409);
    const entry: Entry = { id: this.nextId++, title: title.slice(0, 120) || "Untitled change", author, plan: structuredClone(plan), status: "queued", findings: [], revisions: 0 };
    this.entries.push(entry);
    return entry;
  }

  run(): { checked: number } {
    let checked = 0;
    for (const e of this.entries) {
      if (e.status !== "queued") continue;
      checked++;
      e.findings = review(e.plan).findings;
      e.status = e.findings.length ? "ejected" : "ready";
    }
    return { checked };
  }

  private get(id: number): Entry {
    const e = this.entries.find((x) => x.id === id);
    if (!e) throw new QueueError(`no queue entry ${id}`, 404);
    return e;
  }

  amend(id: number): Entry {
    const e = this.get(id);
    if (e.status !== "ejected") throw new QueueError("only an ejected change can be amended", 409);
    const edits = draftFix(e.plan);
    if (!Object.keys(edits).length) throw new QueueError("No safe code edit exists for this change. A person has to change the approach.", 409);
    const result = verify(e.plan, edits);
    if (!result.accepted || !result.plan) throw new QueueError(`the drafted fix was rejected: ${result.problems.join(" ")}`, 409);
    e.plan = result.plan;
    e.revisions++;
    e.status = "queued";
    e.findings = [];
    return e;
  }

  merge(id: number, approver: string): Entry {
    const e = this.get(id);
    if (e.status !== "ready") throw new QueueError("only a change that passed the gate can merge", 409);
    if (!approver.trim()) throw new QueueError("an approver name is required", 422);
    if (review(e.plan).findings.length) throw new QueueError("the gate found a problem on the final re-check", 409);
    e.status = "merged";
    e.approver = approver.slice(0, 40);
    return e;
  }
}
