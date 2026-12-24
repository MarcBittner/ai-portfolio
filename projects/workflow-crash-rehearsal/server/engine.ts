import { randomUUID } from "node:crypto";
import type { Journal } from "./journal.js";
import { BadAnswer, checkAnswer, readByRule } from "./reading.js";
import type { Changes, Finish, Guards, Job, Listing } from "./types.js";

const TIMEOUT = 400;
const TRIES = 4;

/** The other side said no before doing anything: safe to try again. */
class Refused extends Error {}
/** No answer. The other side may or may not have done the work. */
class NoAnswer extends Error {}
class NeedsPerson extends Error {}
class Conflict extends Error {}

interface Versioned {
  version: number;
  listing: Listing;
}

/** How a step finds out what became of a call that got no answer. */
interface Call<T> {
  step: string;
  label: string;
  send: (key: string) => Promise<T>;
  /** Asks the other side whether the work is done. Returns undefined when it is not. */
  look?: () => Promise<T | undefined>;
  /** True when the other side recognises a repeated key. */
  keyed?: boolean;
}

export class Engine {
  private guards: Guards;

  constructor(
    private job: Job,
    private journal: Journal,
  ) {
    this.guards = job.guards;
  }

  async run(): Promise<Finish> {
    try {
      const { changes, byRule } = await this.once("read", () => this.read());
      for (let round = 1; ; round++) {
        const seen = await this.once(`look ${round}`, () => this.http<Versioned>("GET", "/record"));
        await this.approve(round, changes, seen, byRule);
        try {
          await this.record(round, changes, seen);
          break;
        } catch (e) {
          if (!(e instanceof Conflict) || round >= 5) throw e;
          await this.note("The record changed since it was approved. Ask again with the new record");
        }
      }
      const summary = Object.entries(changes).map(([k, v]) => `${k}: ${v}`).join("; ");
      await this.call({ step: "post", label: "the post on the map listing", keyed: true, send: (key) => this.http("POST", "/posts", { text: summary }, { "idempotency-key": key }) });
      await this.call({
        step: "proof", label: "the print proof",
        send: () => this.http("POST", "/proofs", { reference: this.job.run, text: summary }),
        look: async () => (await this.http<{ id: string }[]>("GET", `/proofs?reference=${this.job.run}`))[0],
      });
      await this.call({ step: "email", label: "the email to the customer", send: () => this.http("POST", "/emails", { text: `Your changes are in: ${summary}` }) });
      return { state: "finished" };
    } catch (e) {
      if (e instanceof NeedsPerson) return { state: "asks", why: e.message };
      return { state: "failed", why: (e as Error).message };
    }
  }

  /** Asks the model. With the check on, a bad answer is replaced by the rule-based reading. */
  private async read(): Promise<{ changes: Changes; byRule: boolean }> {
    const { request } = this.job;
    let why: string;
    for (let attempt = 1; ; attempt++) {
      try {
        const { answer } = await this.http<{ answer: string }>("POST", "/model", { request });
        if (!this.guards.check) return { changes: JSON.parse(answer) as Changes, byRule: false };
        return { changes: checkAnswer(answer, request), byRule: false };
      } catch (e) {
        why = e instanceof BadAnswer ? `Model answer refused: ${e.message}` : e instanceof SyntaxError ? "The answer cannot be read" : "The model does not answer";
        await this.note(why);
        if (e instanceof BadAnswer || attempt >= 3) break;
      }
    }
    if (!this.guards.check) throw new Error(why);
    const byRule = readByRule(request);
    if (!Object.keys(byRule).length) throw new NeedsPerson(`${why}, and the rules find no change in the message either.`);
    await this.note("Read the message by rule instead");
    return { changes: byRule, byRule: true };
  }

  private async approve(round: number, changes: Changes, seen: Versioned, byRule: boolean): Promise<void> {
    const { id } = await this.once(`ask ${round}`, () => this.http<{ id: string }>("POST", "/reviews", { changes, version: seen.version, byRule }));
    await this.once(`approved ${round}`, async () => {
      for (;;) {
        const { approved, sentBack } = await this.http<{ approved: boolean; sentBack: boolean }>("GET", `/reviews/${id}`);
        if (sentBack) throw new NeedsPerson("The rules missed part of the message, so the editor sent it back.");
        if (approved) return true;
        await new Promise((r) => setTimeout(r, 10));
      }
    });
  }

  private async record(round: number, changes: Changes, seen: Versioned): Promise<void> {
    const listing = { ...seen.listing, ...changes };
    const tied = this.guards.version;
    await this.call({
      step: `record ${round}`, label: "the business record",
      send: () => this.http("PUT", "/record", { listing }, tied ? { "if-match": String(seen.version) } : {}),
      // Our own values standing there after a lost answer mean that the update went through.
      look: tied ? async () => {
        const now = await this.http<Versioned>("GET", "/record");
        return Object.entries(changes).every(([k, v]) => now.listing[k as keyof Listing] === v) ? now : undefined;
      } : undefined,
    });
  }

  /** A step that can be repeated without harm: reading, or asking a person. */
  private async once<T>(step: string, work: () => Promise<T>): Promise<T> {
    if (!this.guards.journal) return this.patient(work);
    const before = this.journal.get(this.job.run, step);
    if (before?.status === "done") return JSON.parse(before.result) as T;
    this.journal.start(this.job.run, step, "");
    const result = await this.patient(work);
    this.journal.done(this.job.run, step, result);
    return result;
  }

  private async patient<T>(work: () => Promise<T>): Promise<T> {
    for (let attempt = 1; ; attempt++) {
      try {
        return await work();
      } catch (e) {
        if (!(e instanceof Refused || e instanceof NoAnswer) || attempt >= TRIES) throw e;
      }
    }
  }

  /** A step that changes something outside. It must happen once, whatever happens to this process or to the answer. */
  private async call<T>(c: Call<T>): Promise<T> {
    const { guards, journal, job } = this;
    const before = guards.journal ? journal.get(job.run, c.step) : undefined;
    if (before?.status === "done") return JSON.parse(before.result) as T;
    let key = before?.key || randomUUID();
    let unsure = before?.status === "started";
    if (unsure) await this.note(`Found ${c.label} started and not finished`);
    for (let attempt = 1; ; attempt++) {
      if (unsure) {
        const found = await this.settle(c);
        if (found !== undefined) {
          if (guards.journal) journal.done(job.run, c.step, found);
          return found;
        }
      }
      if (!guards.keys) key = randomUUID();
      if (guards.journal) journal.start(job.run, c.step, key);
      try {
        const result = await c.send(key);
        if (guards.journal) journal.done(job.run, c.step, result);
        return result;
      } catch (e) {
        if (!(e instanceof Refused || e instanceof NoAnswer)) throw e;
        if (attempt >= TRIES) throw new Error(`${c.label} did not go through after ${TRIES} tries`);
        unsure = e instanceof NoAnswer;
        await this.note(unsure ? `No answer about ${c.label}. It may be done or not` : `Refused. Try ${c.label} again`);
      }
    }
  }

  /** Finds out whether an unanswered call was carried out. Undefined means: send it (again). */
  private async settle<T>(c: Call<T>): Promise<T | undefined> {
    if (c.look && (this.guards.lookup || c.step.startsWith("record"))) {
      const found = await this.patient(c.look);
      await this.note(found === undefined ? `Looked for ${c.label}: not there, so send it` : `Looked for ${c.label}: it is there, so do not send it again`);
      return found;
    }
    if (c.keyed && this.guards.keys) {
      await this.note(`Send ${c.label} again with the same key`);
      return undefined;
    }
    if (!c.look && !c.keyed && this.guards.ask && !c.step.startsWith("record")) {
      if (this.job.resumed) return this.job.decision === "sent" ? ({} as T) : undefined;
      throw new NeedsPerson(`Nobody can say whether ${c.label} went out, and the mail service has no way to look. A person decides.`);
    }
    await this.note(`Send ${c.label} again`);
    return undefined;
  }

  private note(text: string): Promise<unknown> {
    return this.http("POST", "/notes", { text });
  }

  private async http<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
    let r: Response;
    let text: string;
    try {
      r = await fetch(this.job.world + path, {
        method, headers: { ...(body ? { "content-type": "application/json" } : {}), ...headers }, body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(TIMEOUT),
      });
      text = await r.text();
    } catch {
      throw new NoAnswer("no answer");
    }
    if (r.status === 503) throw new Refused("refused");
    if (r.status === 412) throw new Conflict("the record changed");
    if (!r.ok) throw new Error(`answered with ${r.status}`);
    return JSON.parse(text) as T;
  }
}
