import { type ChildProcess, fork } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Decision, Field, Finish, Guards, Job, Outcome, Scenario, Verdict, Work } from "./types.js";
import { Outside, World } from "./world.js";

const DELIVERIES = 4;
const PATIENCE = 8000;

/** Keeps one worker process at work and one warm, so that a killed worker is replaced at once. */
export class Rehearsal {
  private world = new World();
  private folder = mkdtempSync(join(tmpdir(), "rehearsal-"));
  private spare: Promise<ChildProcess> | null = null;
  private busy: ChildProcess | null = null;
  private line: Promise<unknown> = Promise.resolve();
  private closed = false;

  static async open(): Promise<Rehearsal> {
    const r = new Rehearsal();
    await r.world.open();
    r.spare = r.start();
    return r;
  }

  private start(): Promise<ChildProcess> {
    const child = fork(fileURLToPath(new URL("./worker.js", import.meta.url)), [], { execArgv: ["--disable-warning=ExperimentalWarning", "--max-old-space-size=32"], stdio: ["ignore", "inherit", "inherit", "ipc"] });
    return new Promise((ok, no) => {
      child.once("message", () => ok(child));
      child.once("error", no);
      child.once("exit", () => no(new Error("a worker did not start")));
    });
  }

  /** Runs one scenario. Rehearsals wait in line, because each one owns the worker. */
  run(work: Work, scenario: Scenario | null, guards: Guards, decision?: Decision): Promise<Outcome> {
    const turn = this.line.then(() => this.one(work, scenario, guards, decision));
    this.line = turn.catch(() => undefined);
    return turn;
  }

  private async one(work: Work, scenario: Scenario | null, guards: Guards, decision?: Decision): Promise<Outcome> {
    const run = randomUUID().slice(0, 8);
    let kills = 0;
    const outside = new Outside(work, scenario, () => {
      kills++;
      this.busy?.kill("SIGKILL");
    });
    const job: Job = { run, world: this.world.add(run, outside), db: join(this.folder, "journal.db"), request: work.request, guards, decision };
    let finish: Finish = { state: "failed", why: "the worker was killed too often" };
    for (let delivery = 1; delivery <= DELIVERIES; delivery++) {
      if (delivery > 1) outside.say("worker", `${this.busy?.connected ? "The" : "A new"} worker ${guards.journal ? "picks up the run and reads the journal" : "starts the job from the beginning"}`);
      const done = await this.deliver(job);
      if (!done) continue;
      finish = done;
      if (done.state !== "asks" || !decision || job.resumed) break;
      job.resumed = true;
      outside.say("worker", `Run stops and asks a person: ${done.why}`);
      outside.say("outside", decision === "sent" ? "Person says: the email went out" : "Person says: the email did not go out, send it");
    }
    this.world.remove(run);
    outside.say("worker", finish.state === "finished" ? "Run finished" : finish.state === "asks" ? `Run stops and asks a person: ${finish.why}` : `Run failed: ${finish.why}`);
    return { scenario, ...judge(outside, finish), log: outside.log, kills,
      left: { listing: outside.listing, posts: outside.posts.length, proofs: outside.proofs.length, emails: outside.emails.length, reviews: outside.reviews.length } };
  }

  /** Hands the job to a worker. Null when the worker died on it. */
  private async deliver(job: Job): Promise<Finish | null> {
    if (!this.busy?.connected) {
      const spare = await this.spare?.catch(() => null);
      this.spare = null;
      this.busy = spare?.connected ? spare : await this.start();
      if (!this.closed) (this.spare = this.start()).catch(() => undefined);
    }
    const child = this.busy;
    return new Promise((ok) => {
      const end = (f: Finish | null) => {
        clearTimeout(timer);
        child.off("message", heard);
        child.off("exit", gone);
        ok(f);
      };
      const heard = (m: unknown) => (m as { run?: string }).run === job.run && end((m as { finish: Finish }).finish);
      const gone = () => {
        this.busy = null;
        end(null);
      };
      const timer = setTimeout(() => child.kill("SIGKILL"), PATIENCE);
      child.on("message", heard);
      child.once("exit", gone);
      child.send(job);
    });
  }

  async close(): Promise<void> {
    this.closed = true;
    await this.line;
    this.busy?.kill();
    (await this.spare?.catch(() => null))?.kill();
    this.world.close();
    rmSync(this.folder, { recursive: true, force: true });
  }
}

/** Looks only at what is left outside, not at what the worker says about itself. */
export function judge(o: Outside, finish: Finish): { verdict: Verdict; why: string } {
  const want = { ...o.work.listing, ...o.edited, ...o.work.changes };
  const off = (Object.keys(want) as (Field | "name")[]).filter((f) => o.listing[f] !== want[f]);
  const counts: [number, string][] = [[o.posts.length, "the post on the map listing"], [o.proofs.length, "the print proof"], [o.emails.length, "the email to the customer"]];
  const twice = counts.filter(([n]) => n > 1), none = counts.filter(([n]) => n === 0);
  const texts = Object.values(o.work.changes);
  const said = [...o.posts.map((p) => p.text), ...o.emails].every((t) => texts.every((v) => t.includes(v)));
  if (twice.length) return { verdict: "twice", why: `T${twice.map(([n, what]) => `${what} went out ${n} times`).join(", and ").slice(1)}.` };
  const touched = o.version > 1 + Object.keys(o.edited).length;
  if ((touched && off.length) || !said) return { verdict: "wrong", why: off.length ? `The record now has the wrong ${off.join(" and ")}: "${o.listing[off[0]!]}" instead of "${want[off[0]!]}".` : "A wrong value was published." };
  if (finish.state === "asks") return { verdict: "asks", why: finish.why };
  if (off.length || none.length) return { verdict: "missing", why: off.length ? "The change was never made, and nobody is told." : `Never sent: ${none.map(([, what]) => what).join(", ")}.` };
  return { verdict: "right", why: o.reviews.length > 1 && !Object.keys(o.edited).length ? "Everything happened once. The editor was asked twice." : "Everything happened once, with the right values." };
}
